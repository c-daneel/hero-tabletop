import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { DRACOLoader } from 'three/examples/jsm/loaders/DRACOLoader.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { sound } from '../audio/sound';
import { createBattleMatTexture, createWoodTablePbrMaps, prewarmWoodTablePbr, type BaseDialModifiers } from './dialTexture';
import { CozyLibraryScenery, prewarmLibraryTextures } from './libraryScenery';
import { MiniatureRig } from './MiniatureRig';
import { evaluateTargetLoS, faceToward, getBlueprint, getFigure } from '../game/engine';
import { ALL_DIORAMA_MODEL_IDS, getMapDefinition, MAP_LIST, resolveTilePropMesh } from '../game/map';
import { ALL_ROSTER_IDS, ROSTER } from '../game/roster';
import type { CombatEvent, GameState, GridCoord, MapId } from '../game/types';

export interface FloatingCallout {
  worldPos: THREE.Vector3;
  text: string;
  color: string;
  big?: boolean;
}

interface ParticlePiece {
  mesh: THREE.Mesh;
  vel: THREE.Vector3;
  rotVel: THREE.Vector3;
  life: number;
  maxLife: number;
  gravity: number;
  bounceFloor: number;
  scaleDecay: boolean;
}

interface ExpandingRing {
  mesh: THREE.Mesh;
  life: number;
  maxLife: number;
  maxScale: number;
}

interface ActiveProjectile {
  mesh: THREE.Group;
  start: THREE.Vector3;
  end: THREE.Vector3;
  progress: number;
  duration: number;
  spinSpeed?: number;
  onArrive: () => void;
}

interface TimedFx {
  obj: THREE.Object3D;
  life: number;
  maxLife: number;
  onUpdate: (t: number, dt: number) => void;
}

function disposeObject3D(root: THREE.Object3D): void {
  root.traverse((child) => {
    if ((child as THREE.Mesh).isMesh) {
      const mesh = child as THREE.Mesh;
      mesh.geometry?.dispose();
      if (Array.isArray(mesh.material)) {
        mesh.material.forEach((m) => m.dispose());
      } else {
        mesh.material?.dispose();
      }
    }
  });
}

const ELEVATED_Y = 0.45;

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export class TabletopScene {
  private readonly container: HTMLElement;
  private readonly renderer: THREE.WebGLRenderer;
  private readonly scene: THREE.Scene;
  private readonly camera: THREE.PerspectiveCamera;
  private readonly controls: OrbitControls;
  private readonly raycaster = new THREE.Raycaster();
  private readonly pointer = new THREE.Vector2();

  private readonly boardGroup = new THREE.Group();
  private readonly libraryScenery = new CozyLibraryScenery();
  private sceneryEnabled = true;
  private readonly overlayGroup = new THREE.Group();
  private readonly fxGroup = new THREE.Group();
  private readonly figuresGroup = new THREE.Group();
  private readonly showcaseGroup = new THREE.Group();
  private showcaseRig: MiniatureRig | null = null;
  private readonly showcaseRigCache = new Map<string, MiniatureRig>();
  private showcaseBpId: string | null = null;
  private showcaseRingMat: THREE.MeshBasicMaterial | null = null;
  private showcaseLight: THREE.PointLight | null = null;
  private showcaseFillLight: THREE.PointLight | null = null;
  private boardFillLight: THREE.PointLight | null = null;
  private showcaseYaw = 0;
  private showcasePitch = 0.16;
  private showcaseDist = 8.4;
  private showcasePivotY = 1.05;
  private showcasePanX = 0;
  private showcasePanY = 0;
  private showcasePanZ = 0;
  private showcaseAutoRotate = true;
  private showcaseCenterYRatio = 0.28;
  private arenaPreviewPane: { cx: number; cy: number; width: number; height: number } | null = null;
  private arenaPreviewYaw = 0.28;
  private arenaPreviewPitch = 0.66;
  private arenaPreviewDist = 15.2;
  private arenaPreviewPanX = 0;
  private arenaPreviewPanZ = 0;

  private highlightInstMesh: THREE.InstancedMesh | null = null;
  private highlightInstMat: THREE.MeshBasicMaterial | null = null;
  private readonly highlightedTileKeys = new Set<string>();
  private readonly boardOwnedGeos: THREE.BufferGeometry[] = [];
  private readonly boardOwnedMats: THREE.Material[] = [];
  private readonly pathMarkers: THREE.Mesh[] = [];
  private readonly losGroup = new THREE.Group();
  private readonly hoverTileMesh: THREE.Mesh;
  private hemiLight!: THREE.HemisphereLight;
  private keyLight!: THREE.DirectionalLight;
  private studioFillLight!: THREE.DirectionalLight;
  private rimLight!: THREE.DirectionalLight;
  private vfxFlashLight!: THREE.PointLight;
  private vfxFlashOwner: THREE.Object3D | null = null;

  private readonly rigs = new Map<string, MiniatureRig>();
  private readonly loadedModels = new Map<string, THREE.Object3D>();
  private readonly pendingLoads = new Map<string, Promise<THREE.Object3D>>();
  private currentBoardLod: 0 | 1 = 1;
  private shadowUpdateCount = 0;
  private readonly gltfLoader: GLTFLoader;
  private readonly dracoLoader: DRACOLoader;
  private readonly catalogUrls: string[];
  private studioEnvMap: THREE.Texture | null = null;
  private prefetchTimer: number | null = null;
  private arenaPrefetchTimer: number | null = null;
  private prewarmGen = 0;
  private builtBoardSignature = '';
  private boardShadersCompiled = false;
  private shadowsDirty = true;
  private shadowCooldown = 0;

  // Shared VFX geometries & material cache (zero per-burst geometry allocations!)
  private readonly sharedSparkGeo = new THREE.DodecahedronGeometry(0.055, 0);
  private readonly sharedShockwaveGeo = new THREE.RingGeometry(0.28, 0.44, 32);
  private readonly sharedPathDotGeo = new THREE.CircleGeometry(0.14, 16);
  private readonly sharedDebrisGeos = [
    new THREE.TetrahedronGeometry(0.11, 0),
    new THREE.BoxGeometry(0.12, 0.07, 0.09),
    new THREE.OctahedronGeometry(0.085, 0),
  ];
  private readonly sharedShrapnelGeos = [
    new THREE.TetrahedronGeometry(0.085, 0),
    new THREE.BoxGeometry(0.11, 0.04, 0.07),
    new THREE.OctahedronGeometry(0.07, 0),
  ];
  private readonly vfxMatCache = new Map<string, THREE.Material>();
  private readonly tmpMatrix = new THREE.Matrix4();
  private readonly tmpQuat = new THREE.Quaternion();
  private readonly tmpPos = new THREE.Vector3();
  private readonly tmpScale = new THREE.Vector3(1, 1, 1);
  private readonly tmpUp = new THREE.Vector3(0, 1, 0);

  private readonly particles: ParticlePiece[] = [];
  private readonly rings: ExpandingRing[] = [];
  private readonly projectiles: ActiveProjectile[] = [];
  private readonly timedFx: TimedFx[] = [];

  private readonly clock = new THREE.Clock();
  private animFrameId = 0;
  private resizeObserver: ResizeObserver | null = null;

  // Dynamic Wizard's Chess Camera Choreography
  public cinematicCamEnabled = true;
  private camOverride: {
    pos: THREE.Vector3;
    target: THREE.Vector3;
    savedPos: THREE.Vector3;
    savedTarget: THREE.Vector3;
    active: boolean;
    returning: boolean;
  } | null = null;
  private shakeIntensity = 0;

  // Interaction callbacks
  public onTileClick?: (coord: GridCoord) => void;
  public onFigureClick?: (figureId: string) => void;
  public onHoverTile?: (coord: GridCoord | null, figureId: string | null) => void;
  public onFloatingCallout?: (callout: FloatingCallout) => void;

  private pointerDownPos = { x: 0, y: 0 };
  private readonly activeDomPointers = new Set<number>();
  private hadMultiTouchGesture = false;
  private boardWidth = 10;
  private boardHeight = 8;
  private isDioramaBoard = false;
  private currentState: GameState | null = null;

  constructor(container: HTMLElement) {
    this.container = container;

    // 1. Renderer with crisp on-demand shadows & filmic tabletop tone mapping
    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setSize(container.clientWidth, container.clientHeight);
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;
    this.renderer.shadowMap.autoUpdate = false;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.08;
    container.appendChild(this.renderer.domElement);

    // 1b. Shared GLTF + Draco Web-Worker Loader (up to 4 parallel workers on Desktop for instant squad loading!)
    this.dracoLoader = new DRACOLoader();
    this.dracoLoader.setDecoderPath('./draco/');
    const hwCores = typeof navigator !== 'undefined' && navigator.hardwareConcurrency ? navigator.hardwareConcurrency : 4;
    this.dracoLoader.setWorkerLimit(Math.min(4, Math.max(2, hwCores - 1)));
    this.dracoLoader.preload();
    this.gltfLoader = new GLTFLoader();
    this.gltfLoader.setDRACOLoader(this.dracoLoader);
    this.catalogUrls = Array.from(
      new Set([
        './models/clix_base.glb',
        './models/action_token.glb',
        ...ALL_DIORAMA_MODEL_IDS.map((id) => `./models/${id}.glb`),
        ...Object.values(ROSTER).map((r) => r.modelFile),
      ]),
    );

    // 2. Scene & moody warm-lit game room atmosphere + ultra-fast procedural Studio Softbox IBL
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color('#0c1018');
    this.scene.fog = new THREE.FogExp2('#0c1018', 0.015);
    this.studioEnvMap = this.createFastStudioEnvMap();

    // 3. Camera & Smooth Tabletop OrbitControls (extended far plane for colossal 24x16 arenas & spacious zoom-out!)
    this.camera = new THREE.PerspectiveCamera(42, container.clientWidth / container.clientHeight, 0.35, 240);
    this.camera.position.set(0, 9.6, 10.0);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.enablePan = true;
    this.controls.screenSpacePanning = false; // Pan smoothly along the horizontal tabletop XZ plane
    this.controls.panSpeed = 1.15;
    this.controls.mouseButtons = {
      LEFT: THREE.MOUSE.ROTATE,
      MIDDLE: THREE.MOUSE.PAN,
      RIGHT: THREE.MOUSE.PAN,
    };
    this.controls.touches = {
      ONE: THREE.TOUCH.ROTATE,
      TWO: THREE.TOUCH.DOLLY_PAN,
    };
    this.controls.minDistance = 3.2;
    this.controls.maxDistance = 36.0;
    this.controls.maxPolarAngle = Math.PI * 0.455;
    this.controls.minPolarAngle = 0.25;
    this.controls.target.set(0, 0.25, 0.55);
    this.controls.update();

    this.setupLighting();

    this.scene.add(this.boardGroup);
    this.scene.add(this.libraryScenery.root);
    this.scene.add(this.overlayGroup);
    this.scene.add(this.figuresGroup);
    this.scene.add(this.fxGroup);
    this.scene.add(this.losGroup);

    // Pre-game Hero-Tabletop Showcase Pedestal (slowly rotates selected hero above the card hand!)
    this.showcaseGroup.visible = false;
    const pedGeo = new THREE.CylinderGeometry(0.92, 1.08, 0.16, 48);
    const pedMat = new THREE.MeshStandardMaterial({
      color: '#111827',
      metalness: 0.55,
      roughness: 0.3,
    });
    const pedMesh = new THREE.Mesh(pedGeo, pedMat);
    pedMesh.position.y = -0.08;
    pedMesh.receiveShadow = true;
    this.showcaseGroup.add(pedMesh);

    const rimGeo = new THREE.TorusGeometry(0.95, 0.026, 12, 56);
    this.showcaseRingMat = new THREE.MeshBasicMaterial({ color: '#facc15' });
    const rimMesh = new THREE.Mesh(rimGeo, this.showcaseRingMat);
    rimMesh.rotation.x = Math.PI / 2;
    rimMesh.position.y = 0.004;
    this.showcaseGroup.add(rimMesh);

    this.showcaseLight = new THREE.PointLight('#eef6ff', 1.85, 9.5, 1.3);
    this.showcaseLight.position.set(1.6, 2.4, 2.8);
    this.showcaseLight.visible = false;
    this.showcaseGroup.add(this.showcaseLight);
    this.showcaseFillLight = new THREE.PointLight('#93c5fd', 1.15, 9.5, 1.4);
    this.showcaseFillLight.position.set(-2.2, 1.5, 2.0);
    this.showcaseFillLight.visible = false;
    this.showcaseGroup.add(this.showcaseFillLight);
    this.scene.add(this.showcaseGroup);

    // Hover tile reticle frame
    const hoverGeo = new THREE.RingGeometry(0.42, 0.485, 4);
    hoverGeo.rotateZ(Math.PI / 4);
    const hoverMat = new THREE.MeshBasicMaterial({
      color: '#f8fafc',
      transparent: true,
      opacity: 0.72,
      side: THREE.DoubleSide,
    });
    this.hoverTileMesh = new THREE.Mesh(hoverGeo, hoverMat);
    this.hoverTileMesh.rotation.x = -Math.PI / 2;
    this.hoverTileMesh.visible = false;
    this.overlayGroup.add(this.hoverTileMesh);

    this.bindEvents();
    this.startLoop();
  }

  private setupLighting(): void {
    // Balanced warm/cool game-room ambient so shadowed crevices & weathered diorama stone stay rich and grounded
    const hemi = new THREE.HemisphereLight('#d8e6ff', '#3a2c22', 0.92);
    this.hemiLight = hemi;
    this.scene.add(hemi);

    // Warm overhead tabletop gaming lamp casting razor-crisp 2048x2048 miniature shadows (on-demand only = 0ms steady cost!)
    const key = new THREE.DirectionalLight('#fff3df', 2.55);
    this.keyLight = key;
    key.position.set(-4.5, 12.5, 5.5);
    key.castShadow = true;
    key.shadow.mapSize.width = 2048;
    key.shadow.mapSize.height = 2048;
    key.shadow.camera.near = 2;
    key.shadow.camera.far = 38;
    const d = 12.5;
    key.shadow.camera.left = -d;
    key.shadow.camera.right = d;
    key.shadow.camera.top = d;
    key.shadow.camera.bottom = -d;
    key.shadow.bias = -0.0004;
    key.shadow.normalBias = 0.018;
    this.scene.add(key);

    // Subtle opposite-side studio fill to sculpt facial planes without washing out diorama shadow contrast
    const studioFill = new THREE.DirectionalLight('#c7dcff', 0.62);
    this.studioFillLight = studioFill;
    studioFill.position.set(6.0, 4.2, 7.0);
    this.scene.add(studioFill);

    // Cool comic-book rim backlight to pop painted miniature silhouettes
    const rim = new THREE.DirectionalLight('#7dd3fc', 0.95);
    this.rimLight = rim;
    rim.position.set(6.5, 7.5, -8.5);
    this.scene.add(rim);

    // Permanent reusable VFX impact flash light (intensity=0 when idle) so spawning lightning/energy bolts
    // never changes NUM_POINT_LIGHTS or triggers synchronous WebGL shader recompiles mid-attack!
    this.vfxFlashLight = new THREE.PointLight('#38bdf8', 0, 7.5, 1.5);
    this.vfxFlashLight.castShadow = false;
    this.scene.add(this.vfxFlashLight);

    this.boardFillLight = null;
  }

  public setSceneryEnabled(enabled: boolean): void {
    if (this.sceneryEnabled === enabled) return;
    this.sceneryEnabled = enabled;
    this.syncSceneryAppearance();
  }

  public isSceneryEnabled(): boolean {
    return this.sceneryEnabled;
  }

  private syncSceneryAppearance(): void {
    const showLibrary = !this.showcaseBpId && this.sceneryEnabled;
    this.libraryScenery.root.visible = showLibrary;

    const maxDim = Math.max(8, this.boardWidth, this.boardHeight);
    const boardScale = Math.max(this.boardWidth / 10, this.boardHeight / 8);

    if (showLibrary) {
      // Cozy dimly-lit candlelit library atmosphere (keeps tabletop diorama heroically crisp while walls sit in warm depth!)
      this.scene.background = new THREE.Color('#110a06');
      if (this.scene.fog instanceof THREE.FogExp2) {
        this.scene.fog.color.set('#160d08');
        this.scene.fog.density = Math.min(0.011, 0.145 / maxDim);
      }
      this.hemiLight.color.set('#ffdfb4');
      this.hemiLight.groundColor.set('#28160c');
      this.hemiLight.intensity = 0.78;
      this.keyLight.color.set('#ffecd2');
      this.keyLight.intensity = 2.38;
      this.studioFillLight.color.set('#ffd29e');
      this.studioFillLight.intensity = 0.48;
      this.rimLight.color.set('#94b8e6');
      this.rimLight.intensity = 0.68;
      this.controls.maxDistance = Math.max(34.0, 28.0 * boardScale);
    } else {
      // Crisp dark studio void (Scenery OFF or Screen 1 Hero Pedestal)
      this.scene.background = new THREE.Color('#0c1018');
      if (this.scene.fog instanceof THREE.FogExp2) {
        this.scene.fog.color.set('#0c1018');
        this.scene.fog.density = Math.min(0.010, 0.11 / maxDim);
      }
      this.hemiLight.color.set('#d8e6ff');
      this.hemiLight.groundColor.set('#3a2c22');
      this.hemiLight.intensity = 0.92;
      this.keyLight.color.set('#fff3df');
      this.keyLight.intensity = 2.55;
      this.studioFillLight.color.set('#c7dcff');
      this.studioFillLight.intensity = 0.62;
      this.rimLight.color.set('#7dd3fc');
      this.rimLight.intensity = 0.95;
      this.controls.maxDistance = Math.max(54.0, 38.0 * boardScale);
    }
  }

  /** Smoothly keeps camera inside the cozy library walls/ceiling without breaking orbit centering. */
  private clampCameraInsideLibrary(target: THREE.Vector3, camPos: THREE.Vector3): void {
    if (!this.libraryScenery.root.visible) return;
    const b = this.libraryScenery.getRoomBounds();
    const ox = camPos.x - target.x;
    const oy = camPos.y - target.y;
    const oz = camPos.z - target.z;
    let t = 1.0;
    if (ox > 1e-4) t = Math.min(t, (b.halfW - target.x) / ox);
    else if (ox < -1e-4) t = Math.min(t, (-b.halfW - target.x) / ox);
    if (oz > 1e-4) t = Math.min(t, (b.halfD - target.z) / oz);
    else if (oz < -1e-4) t = Math.min(t, (-b.halfD - target.z) / oz);
    if (oy > 1e-4) t = Math.min(t, (b.maxY - target.y) / oy);
    else if (oy < -1e-4) t = Math.min(t, (b.minY - target.y) / oy);
    if (t < 1.0 && t > 0.12) {
      camPos.set(target.x + ox * t, target.y + oy * t, target.z + oz * t);
    }
  }

  public markShadowsDirty(): void {
    this.shadowsDirty = true;
  }

  /** Builds a crisp studio softbox PMREM envMap from a lightweight 64x32 equirectangular DataTexture (<20ms vs ~1.8s RoomEnvironment!). */
  private createFastStudioEnvMap(): THREE.Texture {
    const w = 64;
    const h = 32;
    const data = new Uint8Array(w * h * 4);
    for (let y = 0; y < h; y++) {
      const v = (y + 0.5) / h;
      const theta = v * Math.PI; // 0 = +Y ceiling, PI = -Y floor
      const dy = Math.cos(theta);
      const sinT = Math.sin(theta);
      for (let x = 0; x < w; x++) {
        const u = (x + 0.5) / w;
        const phi = u * Math.PI * 2;
        const dx = Math.cos(phi) * sinT;
        const dz = Math.sin(phi) * sinT;

        // Warm-cool tabletop room ambient gradient
        const upT = Math.max(0, Math.min(1, dy * 0.5 + 0.5));
        let r = 0.14 + upT * 0.30;
        let g = 0.13 + upT * 0.34;
        let b = 0.17 + upT * 0.44;

        // Overhead warm gaming lamp softbox
        const keyDot = Math.max(0, dx * -0.34 + dy * 0.85 + dz * 0.40);
        const keyPanel = Math.pow(keyDot, 6.0) * 1.45;
        r += keyPanel * 1.0;
        g += keyPanel * 0.96;
        b += keyPanel * 0.90;

        // Cool opposite fill & rim softboxes for heroic metallic highlights
        const fillDot = Math.max(0, dx * 0.65 + dy * 0.40 + dz * 0.64);
        const fillPanel = Math.pow(fillDot, 7.0) * 0.85;
        r += fillPanel * 0.78;
        g += fillPanel * 0.88;
        b += fillPanel * 1.0;

        const rimDot = Math.max(0, dx * 0.45 + dy * 0.52 + dz * -0.72);
        const rimPanel = Math.pow(rimDot, 8.0) * 0.95;
        r += rimPanel * 0.65;
        g += rimPanel * 0.86;
        b += rimPanel * 1.0;

        const idx = (y * w + x) * 4;
        data[idx] = Math.min(255, Math.round(r * 255));
        data[idx + 1] = Math.min(255, Math.round(g * 255));
        data[idx + 2] = Math.min(255, Math.round(b * 255));
        data[idx + 3] = 255;
      }
    }
    const equirect = new THREE.DataTexture(data, w, h, THREE.RGBAFormat);
    equirect.colorSpace = THREE.SRGBColorSpace;
    equirect.mapping = THREE.EquirectangularReflectionMapping;
    equirect.needsUpdate = true;

    const pmrem = new THREE.PMREMGenerator(this.renderer);
    const envTex = pmrem.fromEquirectangular(equirect).texture;
    equirect.dispose();
    pmrem.dispose();
    return envTex;
  }

  /** Fast-path material optimization: keeps full PBR + Studio IBL on metallic/glossy armor, converts matte surfaces to fast Phong/Lambert (4-5x fewer fragment ALUs, identical collectible look!). */
  private optimizeLoadedScene(root: THREE.Object3D, isTerrain = false): void {
    const envMap = this.studioEnvMap;
    const converted = new Map<THREE.Material, THREE.Material>();

    const maxAniso = Math.min(16, this.renderer.capabilities.getMaxAnisotropy());
    const boostTex = (tex: THREE.Texture | null | undefined) => {
      if (!tex) return;
      tex.anisotropy = maxAniso;
    };

    const upgradeMat = (m: THREE.Material): THREE.Material => {
      const hit = converted.get(m);
      if (hit) return hit;
      const std = m as THREE.MeshStandardMaterial;
      if (!('metalness' in std)) return m;

      boostTex(std.map);
      boostTex(std.normalMap);
      boostTex(std.roughnessMap);
      boostTex(std.metalnessMap);
      boostTex(std.emissiveMap);

      const phys = m as THREE.MeshPhysicalMaterial;
      const hasCoat = typeof phys.clearcoat === 'number' && phys.clearcoat > 0.08;
      const isMetallic = std.metalness >= 0.25;
      const hasPbrMaps = Boolean(
        std.normalMap || std.bumpMap || std.roughnessMap || std.metalnessMap || std.emissiveMap,
      );

      if (isMetallic || hasCoat || hasPbrMaps) {
        std.envMap = envMap;
        std.envMapIntensity = isTerrain && !isMetallic ? 0.38 : 0.85;
        converted.set(m, std);
        return std;
      }

      // Rough matte terrain (asphalt, concrete, rubble, wood) -> ultra-fast MeshLambertMaterial!
      // Satin collectible resin heroes/props -> crisp MeshPhongMaterial with matched subtle sheen!
      let fast: THREE.Material;
      if (isTerrain && std.roughness >= 0.52) {
        fast = new THREE.MeshLambertMaterial({
          name: std.name,
          color: std.color,
          map: std.map,
          vertexColors: std.vertexColors,
          emissive: std.emissive,
          emissiveIntensity: std.emissiveIntensity,
          transparent: std.transparent,
          opacity: std.opacity,
          side: std.side,
          depthWrite: std.depthWrite,
          alphaTest: std.alphaTest,
        });
      } else {
        const gloss = Math.max(0, Math.min(1, 1 - std.roughness));
        const specLum = Math.round(18 + gloss * 48);
        fast = new THREE.MeshPhongMaterial({
          name: std.name,
          color: std.color,
          map: std.map,
          vertexColors: std.vertexColors,
          emissive: std.emissive,
          emissiveIntensity: std.emissiveIntensity,
          specular: new THREE.Color((specLum << 16) | (specLum << 8) | Math.min(255, specLum + 6)),
          shininess: Math.max(8, Math.round(10 + gloss * 46)),
          transparent: std.transparent,
          opacity: std.opacity,
          side: std.side,
          depthWrite: std.depthWrite,
          alphaTest: std.alphaTest,
        });
      }
      converted.set(m, fast);
      return fast;
    };

    root.traverse((child) => {
      if (!(child as THREE.Mesh).isMesh) return;
      const mesh = child as THREE.Mesh;
      if (Array.isArray(mesh.material)) {
        mesh.material = mesh.material.map(upgradeMat);
      } else if (mesh.material) {
        mesh.material = upgradeMat(mesh.material);
      }
    });
  }

  private loadModelUrl(url: string): Promise<THREE.Object3D> {
    const cached = this.loadedModels.get(url);
    if (cached) return Promise.resolve(cached);
    const inflight = this.pendingLoads.get(url);
    if (inflight) return inflight;
    const isTerrain = url.includes('/terrain_') || url.includes('/diorama_');
    const hash = typeof __MODEL_HASHES__ !== 'undefined' ? __MODEL_HASHES__[url] : undefined;
    const fetchUrl = hash ? `${url}?v=${hash}` : url;
    const p = new Promise<THREE.Object3D>((resolve, reject) => {
      this.gltfLoader.load(
        fetchUrl,
        (gltf) => {
          this.optimizeLoadedScene(gltf.scene, isTerrain);
          this.loadedModels.set(url, gltf.scene);
          this.pendingLoads.delete(url);
          resolve(gltf.scene);
        },
        undefined,
        (err) => {
          this.pendingLoads.delete(url);
          reject(new Error(`Failed to load ${fetchUrl}: ${String(err)}`));
        },
      );
    });
    this.pendingLoads.set(url, p);
    return p;
  }

  public async ensureUrlsLoaded(urls: string[]): Promise<void> {
    const missing = Array.from(new Set(urls)).filter((u) => !this.loadedModels.has(u));
    if (missing.length === 0) return;
    await Promise.all(missing.map((u) => this.loadModelUrl(u)));
  }

  /** Fast startup: loads ONLY base, action token & initial hero (~280 KB Draco), then gently prefetches neighbors! */
  public async loadEssentialAssets(initialHeroId: string): Promise<void> {
    const bp = ROSTER[initialHeroId];
    const essential = ['./models/clix_base.glb', './models/action_token.glb'];
    if (bp) essential.push(bp.modelFile);
    await this.ensureUrlsLoaded(essential);
    this.scheduleNeighborPrefetch(initialHeroId);
  }

  public async ensureHeroLoaded(blueprintId: string): Promise<void> {
    const bp = ROSTER[blueprintId];
    const urls = ['./models/clix_base.glb', './models/action_token.glb'];
    if (bp) urls.push(bp.modelFile);
    await this.ensureUrlsLoaded(urls);
    this.scheduleNeighborPrefetch(blueprintId);
  }

  private getMedModelUrl(blueprintId: string): string {
    return `./models/med/${blueprintId}.glb`;
  }

  public async ensureStateAssetsLoaded(state: GameState): Promise<void> {
    const urls: string[] = ['./models/clix_base.glb', './models/action_token.glb'];
    const mapDef = getMapDefinition(state.mapId);
    if (mapDef.dioramaModel) {
      urls.push(`./models/${mapDef.dioramaModel}.glb`);
    } else {
      for (let y = 0; y < state.height; y++) {
        for (let x = 0; x < state.width; x++) {
          const tile = state.tiles[y][x];
          const resolved = resolveTilePropMesh(state.mapId, tile.propVariant, x, y);
          if (resolved) urls.push(`./models/${resolved.meshId}.glb`);
        }
      }
    }
    const heroIds = new Set<string>();
    for (const fig of state.figures) {
      const bp = getBlueprint(fig);
      if (bp) heroIds.add(bp.id);
    }
    await Promise.all([
      this.ensureUrlsLoaded(urls),
      ...Array.from(heroIds).map((id) =>
        this.loadModelUrl(this.getMedModelUrl(id)).catch(() => {
          const bp = ROSTER[id];
          return bp ? this.loadModelUrl(bp.modelFile) : undefined;
        }),
      ),
    ]);
  }

  private computeBoardSignature(state: GameState): string {
    const figSig = state.figures.map((f) => `${f.instanceId}:${f.blueprintId}:${f.team}`).join(',');
    return `${state.mapId}|${state.width}x${state.height}|${figSig}`;
  }

  public isBoardBuiltFor(state: GameState): boolean {
    return this.builtBoardSignature !== '' && this.builtBoardSignature === this.computeBoardSignature(state);
  }

  /**
   * Quietly preloads the selected arena diorama, squad med-res models, walnut PBR table,
   * cozy library textures/geometry, and pre-compiles WebGL shaders while on Screen 1 (Hero Selection)
   * so clicking "Arena" switches in <16ms with zero freeze!
   */
  public async prewarmArenaState(state: GameState): Promise<void> {
    if (this.isBoardBuiltFor(state) && this.boardShadersCompiled) return;
    const gen = ++this.prewarmGen;
    const yieldIdle = (ms = 40) =>
      new Promise<void>((resolve) => {
        const ric = (window as unknown as { requestIdleCallback?: (cb: () => void, opts?: { timeout: number }) => void })
          .requestIdleCallback;
        if (ric) ric(() => resolve(), { timeout: ms + 120 });
        else window.setTimeout(resolve, ms);
      });

    try {
      // 1. Download & Draco-decode selected diorama + squad med-res models on background Web Workers
      await this.ensureStateAssetsLoaded(state);
      if (gen !== this.prewarmGen) return;

      // 2. Stagger procedural Canvas2D texture painting across idle frames (0 frame drops on Screen 1!)
      await yieldIdle(30);
      if (gen !== this.prewarmGen) return;
      prewarmWoodTablePbr();

      await yieldIdle(30);
      if (gen !== this.prewarmGen) return;
      prewarmLibraryTextures();

      // 3. Build the hidden board + walnut table + library room + 6 rigs while Screen 1 stays untouched
      await yieldIdle(35);
      if (gen !== this.prewarmGen) return;
      if (this.showcaseBpId && !this.isBoardBuiltFor(state)) {
        this.buildFromState(state);
      }

      // 4. Pre-upload EVERY board, miniature & library texture/mipmap to GPU in tiny idle chunks
      //    so Screen 1 stays silky 60fps and Screen 2 does ZERO lazy gl.texImage2D stalls!
      if (gen !== this.prewarmGen || !this.showcaseBpId) return;
      const texturesToInit = new Set<THREE.Texture>();
      const collectTextures = (root: THREE.Object3D) => {
        root.traverse((obj) => {
          const m = obj as THREE.Mesh;
          if (!m.material) return;
          const mats = Array.isArray(m.material) ? m.material : [m.material];
          for (const mat of mats) {
            const std = mat as THREE.MeshStandardMaterial;
            if (std.map) texturesToInit.add(std.map);
            if (std.normalMap) texturesToInit.add(std.normalMap);
            if (std.roughnessMap) texturesToInit.add(std.roughnessMap);
            if (std.metalnessMap) texturesToInit.add(std.metalnessMap);
            if (std.bumpMap) texturesToInit.add(std.bumpMap);
            if (std.emissiveMap) texturesToInit.add(std.emissiveMap);
          }
        });
      };
      collectTextures(this.boardGroup);
      collectTextures(this.figuresGroup);
      collectTextures(this.libraryScenery.root);
      const texList = Array.from(texturesToInit);
      for (let i = 0; i < texList.length; i += 4) {
        if (gen !== this.prewarmGen || !this.showcaseBpId) return;
        for (let k = i; k < Math.min(texList.length, i + 4); k++) {
          this.renderer.initTexture(texList[k]);
        }
        await yieldIdle(16);
      }

      // 5. Compile ALL exact on-screen (ACESFilmic + sRGB + shadowMap + 3 library PointLights) WebGL shader programs
      //    while renderTarget is null (the REAL canvas format!) so Screen 1 -> Screen 2 compiles ZERO new shaders!
      if (gen !== this.prewarmGen || !this.showcaseBpId) return;
      if (!this.boardShadersCompiled) {
        this.boardShadersCompiled = true;
        const prevBoardVis = this.boardGroup.visible;
        const prevFigVis = this.figuresGroup.visible;
        const prevLibVis = this.libraryScenery.root.visible;
        const prevShowVis = this.showcaseGroup.visible;
        const prevShowL1 = this.showcaseLight ? this.showcaseLight.visible : false;
        const prevShowL2 = this.showcaseFillLight ? this.showcaseFillLight.visible : false;
        const prevCast = this.keyLight.castShadow;

        this.showcaseGroup.visible = false;
        if (this.showcaseLight) this.showcaseLight.visible = false;
        if (this.showcaseFillLight) this.showcaseFillLight.visible = false;
        this.boardGroup.visible = true;
        this.figuresGroup.visible = true;
        this.libraryScenery.root.visible = this.sceneryEnabled;
        this.keyLight.castShadow = true;

        this.renderer.compile(this.scene, this.camera);

        this.showcaseGroup.visible = prevShowVis;
        if (this.showcaseLight) this.showcaseLight.visible = prevShowL1;
        if (this.showcaseFillLight) this.showcaseFillLight.visible = prevShowL2;
        this.boardGroup.visible = prevBoardVis;
        this.figuresGroup.visible = prevFigVis;
        this.libraryScenery.root.visible = prevLibVis;
        this.keyLight.castShadow = prevCast;
      }
    } catch {
      // Background preload failures are non-fatal; Screen 2 will retry on demand
    }
  }

  /** Staggered background prefetch of neighboring arena dioramas on Screen 2 so list browsing feels instant. */
  public prefetchNeighborArenas(currentMapId: MapId): void {
    if (this.arenaPrefetchTimer !== null) window.clearTimeout(this.arenaPrefetchTimer);
    this.arenaPrefetchTimer = window.setTimeout(() => {
      this.arenaPrefetchTimer = null;
      const idx = MAP_LIST.findIndex((m) => m.id === currentMapId);
      if (idx < 0) return;
      const neighbors = [MAP_LIST[idx + 1], MAP_LIST[idx + 2], MAP_LIST[idx - 1]].filter(Boolean);
      const nextUrls: string[] = [];
      for (const m of neighbors) {
        if (!m.dioramaModel) continue;
        const u = `./models/${m.dioramaModel}.glb`;
        if (!this.loadedModels.has(u) && !this.pendingLoads.has(u)) {
          nextUrls.push(u);
        }
      }
      // Load sequentially one-by-one in the background so we never saturate bandwidth
      void (async () => {
        for (const u of nextUrls) {
          if (this.loadedModels.has(u) || this.pendingLoads.has(u)) continue;
          try {
            await this.loadModelUrl(u);
          } catch {
            // ignore
          }
        }
      })();
    }, 320);
  }

  /** Quietly warms the 3 adjacent cards in the hand so flipping cards feels instant without flooding boot bandwidth! */
  private scheduleNeighborPrefetch(focusedHeroId: string): void {
    if (this.prefetchTimer !== null) window.clearTimeout(this.prefetchTimer);
    this.prefetchTimer = window.setTimeout(() => {
      this.prefetchTimer = null;
      const idx = ALL_ROSTER_IDS.indexOf(focusedHeroId as (typeof ALL_ROSTER_IDS)[number]);
      if (idx < 0) return;
      const n = ALL_ROSTER_IDS.length;
      const neighbors = [
        ALL_ROSTER_IDS[(idx + 1) % n],
        ALL_ROSTER_IDS[(idx + 2) % n],
        ALL_ROSTER_IDS[(idx - 1 + n) % n],
      ];
      for (const id of neighbors) {
        const bp = ROSTER[id];
        if (bp && !this.loadedModels.has(bp.modelFile) && !this.pendingLoads.has(bp.modelFile)) {
          void this.loadModelUrl(bp.modelFile).catch(() => {});
        }
      }
    }, 280);
  }

  public async loadAllAssets(): Promise<void> {
    await this.ensureUrlsLoaded(this.catalogUrls);
  }

  public getElevationY(elevation: number): number {
    if (elevation <= 0) return 0;
    const mapDef = getMapDefinition(this.currentState?.mapId);
    if (mapDef.elevHeights && mapDef.elevHeights[elevation] !== undefined) {
      return mapDef.elevHeights[elevation];
    }
    return elevation * ELEVATED_Y;
  }

  public gridToWorld(coord: GridCoord, elevation = 0): THREE.Vector3 {
    const x = coord.x - (this.boardWidth - 1) / 2;
    const z = coord.y - (this.boardHeight - 1) / 2;
    const y = this.getElevationY(elevation);
    return new THREE.Vector3(x, y, z);
  }

  public getTileElevation(coord: GridCoord): number {
    return this.currentState?.tiles[coord.y]?.[coord.x]?.elevation ?? 0;
  }

  public buildFromState(state: GameState): void {
    const nextSig = this.computeBoardSignature(state);
    if (this.builtBoardSignature === nextSig && this.rigs.size === state.figures.length) {
      // Fast path: board, walnut table, library scenery & rigs already pre-built for this exact arena + squads (<0.5ms!)
      this.currentState = state;
      this.boardWidth = state.width;
      this.boardHeight = state.height;
      this.clearHighlights();
      this.clearLoS();
      this.syncFiguresFromState(state);
      this.syncSceneryAppearance();
      this.markShadowsDirty();
      return;
    }

    this.currentState = state;
    this.boardWidth = state.width;
    this.boardHeight = state.height;
    this.builtBoardSignature = '';

    // Clear previous board & rigs cleanly (disposing owned board geometries/materials without touching cached GLB assets!)
    this.boardGroup.clear();
    for (const g of this.boardOwnedGeos) g.dispose();
    this.boardOwnedGeos.length = 0;
    for (const m of this.boardOwnedMats) m.dispose();
    this.boardOwnedMats.length = 0;
    if (this.highlightInstMesh) {
      this.overlayGroup.remove(this.highlightInstMesh);
      this.highlightInstMesh.geometry.dispose();
      this.highlightInstMat?.dispose();
      this.highlightInstMesh = null;
      this.highlightInstMat = null;
    }
    this.clearHighlights();
    this.clearLoS();

    for (const rig of this.rigs.values()) {
      rig.dispose();
    }
    this.rigs.clear();
    this.figuresGroup.clear();

    const mapDef = getMapDefinition(state.mapId);
    const boardScale = Math.max(state.width / 10, state.height / 8);

    // Dynamically expand shadow frustum, fog clarity, and zoom limits for Huge / Massive / Colossal boards!
    if (this.keyLight) {
      const shadowSpan = Math.max(11.5, Math.max(state.width, state.height) * 0.78);
      this.keyLight.position.set(-4.5 * Math.min(2.0, boardScale), 12.5 * Math.max(1.0, boardScale * 0.72), 5.5 * Math.min(2.0, boardScale));
      this.keyLight.shadow.camera.left = -shadowSpan;
      this.keyLight.shadow.camera.right = shadowSpan;
      this.keyLight.shadow.camera.top = shadowSpan;
      this.keyLight.shadow.camera.bottom = -shadowSpan;
      this.keyLight.shadow.camera.far = 36 + Math.max(state.width, state.height) * 1.8;
      this.keyLight.shadow.camera.updateProjectionMatrix();
    }
    if (this.scene.fog instanceof THREE.FogExp2) {
      this.scene.fog.density = Math.min(0.015, 0.15 / Math.max(state.width, state.height));
    }
    this.controls.maxDistance = Math.max(26.0, 22.0 * boardScale);

    const isDiorama = Boolean(mapDef.dioramaModel);
    this.isDioramaBoard = isDiorama;

    // 1. Handcrafted Antique Multi-Plank Walnut Gaming Table Surface + Stepped Mahogany Molding & Brass Corner Inlays
    //    (Generous margin around any board size so full-scale hardcover books & study props sit comfortably!)
    const woodPbr = createWoodTablePbrMaps();
    const tableW = Math.max(24.0, state.width + 15.0);
    const tableD = Math.max(19.5, state.height + 12.5);
    const tableThick = 0.56;
    const tableTopY = isDiorama ? -0.40 : -0.12;
    const repX = Math.max(1.4, tableW / 10.5);
    const repZ = Math.max(1.1, tableD / 10.5);
    woodPbr.albedo.repeat.set(repX, repZ);
    woodPbr.bump.repeat.set(repX, repZ);
    woodPbr.roughness.repeat.set(repX, repZ);

    const tableGeo = new THREE.BoxGeometry(tableW, tableThick, tableD);
    const tableMat = new THREE.MeshStandardMaterial({
      map: woodPbr.albedo,
      bumpMap: woodPbr.bump,
      bumpScale: 0.045,
      roughness: 0.92,
      metalness: 0.0,
      envMap: this.studioEnvMap,
      envMapIntensity: 0.14,
    });
    this.boardOwnedGeos.push(tableGeo);
    this.boardOwnedMats.push(tableMat);
    const tableMesh = new THREE.Mesh(tableGeo, tableMat);
    tableMesh.position.set(0, tableTopY - tableThick * 0.5, 0);
    tableMesh.receiveShadow = isDiorama;
    tableMesh.matrixAutoUpdate = false;
    tableMesh.updateMatrix();
    this.boardGroup.add(tableMesh);

    // Sculpted beveled dark-mahogany outer rim molding & antique-brass corner brackets around the walnut table
    const rimWoodMat = new THREE.MeshStandardMaterial({
      color: '#26150c',
      roughness: 0.66,
      metalness: 0.03,
      envMap: this.studioEnvMap,
      envMapIntensity: 0.24,
    });
    const rimBrassMat = new THREE.MeshStandardMaterial({
      color: '#c79a40',
      roughness: 0.30,
      metalness: 0.84,
      envMap: this.studioEnvMap,
      envMapIntensity: 0.92,
    });
    this.boardOwnedMats.push(rimWoodMat, rimBrassMat);

    const moldingH = tableThick + 0.07;
    const moldingW = 0.38;
    const nsMoldGeo = new THREE.BoxGeometry(tableW + moldingW * 2, moldingH, moldingW);
    const ewMoldGeo = new THREE.BoxGeometry(moldingW, moldingH, tableD - 0.06);
    const cornerGeo = new THREE.BoxGeometry(0.66, moldingH + 0.025, 0.66);
    this.boardOwnedGeos.push(nsMoldGeo, ewMoldGeo, cornerGeo);

    for (const sz of [-1, 1]) {
      const m = new THREE.Mesh(nsMoldGeo, rimWoodMat);
      m.position.set(0, tableTopY - tableThick * 0.5 - 0.015, sz * (tableD * 0.5 + moldingW * 0.5 - 0.02));
      m.matrixAutoUpdate = false;
      m.updateMatrix();
      this.boardGroup.add(m);
    }
    for (const sx of [-1, 1]) {
      const m = new THREE.Mesh(ewMoldGeo, rimWoodMat);
      m.position.set(sx * (tableW * 0.5 + moldingW * 0.5 - 0.02), tableTopY - tableThick * 0.5 - 0.015, 0);
      m.matrixAutoUpdate = false;
      m.updateMatrix();
      this.boardGroup.add(m);
      for (const sz of [-1, 1]) {
        const cb = new THREE.Mesh(cornerGeo, rimBrassMat);
        cb.position.set(sx * (tableW * 0.5 + 0.08), tableTopY - tableThick * 0.5 - 0.01, sz * (tableD * 0.5 + 0.08));
        cb.matrixAutoUpdate = false;
        cb.updateMatrix();
        this.boardGroup.add(cb);
      }
    }

    // Build / update Cozy Candlelit Library Study Room scaled around this board & table
    this.libraryScenery.rebuildForBoard(state.width, state.height, tableW, tableD, tableTopY, this.studioEnvMap);
    this.syncSceneryAppearance();

    if (isDiorama && mapDef.dioramaModel) {
      // FULL-3D SCULPTED DIORAMA BOARD (Unified sculpted terrain, recessed lava, bridges, stairs & perimeter landmarks!)
      const dioramaTpl = this.loadedModels.get(`./models/${mapDef.dioramaModel}.glb`);
      if (dioramaTpl) {
        const dioramaClone = dioramaTpl.clone(true);
        dioramaClone.traverse((c) => {
          if (!(c as THREE.Mesh).isMesh) return;
          const m = c as THREE.Mesh;
          const mats = Array.isArray(m.material) ? m.material : [m.material];
          const isTrans = mats.some((mt) => mt && (mt as THREE.Material).transparent);
          if (!m.geometry.boundingBox) m.geometry.computeBoundingBox();
          const maxY = m.geometry.boundingBox ? m.geometry.boundingBox.max.y : 1;
          // Flat floor/chasm/lower-plinth meshes (maxY < 0.08) never cast visible shadows onto the board!
          m.castShadow = !isTrans && maxY >= 0.08;
          m.receiveShadow = !isTrans;
          m.matrixAutoUpdate = false;
          m.updateMatrix();
        });
        dioramaClone.matrixAutoUpdate = false;
        dioramaClone.updateMatrix();
        this.boardGroup.add(dioramaClone);
      }

      // Subtle translucent deployment-zone strip indicators on North/South start rows
      const zoneGeo = new THREE.PlaneGeometry(state.width - 0.24, 0.055);
      zoneGeo.rotateX(-Math.PI / 2);
      const heroZoneMat = new THREE.MeshBasicMaterial({ color: '#3b82f6', transparent: true, opacity: 0.34, depthWrite: false });
      const vilZoneMat = new THREE.MeshBasicMaterial({ color: '#ef4444', transparent: true, opacity: 0.34, depthWrite: false });
      this.boardOwnedGeos.push(zoneGeo);
      this.boardOwnedMats.push(heroZoneMat, vilZoneMat);
      const hz = new THREE.Mesh(zoneGeo, heroZoneMat);
      hz.position.set(0, 0.008, state.height / 2 - 1.0);
      hz.matrixAutoUpdate = false;
      hz.updateMatrix();
      this.boardGroup.add(hz);
      const vz = new THREE.Mesh(zoneGeo, vilZoneMat);
      vz.position.set(0, 0.008, -(state.height / 2 - 1.0));
      vz.matrixAutoUpdate = false;
      vz.updateMatrix();
      this.boardGroup.add(vz);
    } else {
      // 2. Beveled Matte-Black & Theme-Accented Tabletop Game Board Frame
      const frameW = state.width + 0.56;
      const frameH = state.height + 0.56;
      const frameGeo = new THREE.BoxGeometry(frameW, 0.24, frameH);
      const frameMat = new THREE.MeshLambertMaterial({ color: '#141a28' });
      this.boardOwnedGeos.push(frameGeo);
      this.boardOwnedMats.push(frameMat);
      const frameMesh = new THREE.Mesh(frameGeo, frameMat);
      frameMesh.position.set(0, -0.135, 0);
      frameMesh.receiveShadow = false;
      frameMesh.castShadow = false;
      frameMesh.matrixAutoUpdate = false;
      frameMesh.updateMatrix();
      this.boardGroup.add(frameMesh);

      // Theme-matched brushed metallic outer tabletop accent lip
      const trimMat = new THREE.MeshStandardMaterial({
        color: mapDef.trimColor,
        metalness: 0.78,
        roughness: 0.30,
        envMap: this.studioEnvMap,
        envMapIntensity: 0.72,
      });
      this.boardOwnedMats.push(trimMat);
      const trimBars: Array<[number, number, number, number, number]> = [
        [frameW + 0.06, 0.04, 0.05, 0, -frameH / 2 - 0.01],
        [frameW + 0.06, 0.04, 0.05, 0, frameH / 2 + 0.01],
        [0.05, 0.04, frameH + 0.06, -frameW / 2 - 0.01, 0],
        [0.05, 0.04, frameH + 0.06, frameW / 2 + 0.01, 0],
      ];
      for (const [w, h, d, x, z] of trimBars) {
        const barGeo = new THREE.BoxGeometry(w, h, d);
        this.boardOwnedGeos.push(barGeo);
        const bar = new THREE.Mesh(barGeo, trimMat);
        bar.position.set(x, -0.02, z);
        bar.matrixAutoUpdate = false;
        bar.updateMatrix();
        this.boardGroup.add(bar);
      }

      // 3. Bespoke Painted Hero-Tabletop Battle Mat Surface for Selected Custom Map (cached!)
      const matTex = createBattleMatTexture(state.width, state.height, mapDef.theme);
      const matGeo = new THREE.PlaneGeometry(state.width, state.height);
      const battleMat = new THREE.MeshLambertMaterial({ map: matTex });
      this.boardOwnedGeos.push(matGeo);
      this.boardOwnedMats.push(battleMat);
      const battleMatMesh = new THREE.Mesh(matGeo, battleMat);
      battleMatMesh.rotation.x = -Math.PI / 2;
      battleMatMesh.position.y = 0.0;
      battleMatMesh.receiveShadow = true;
      battleMatMesh.matrixAutoUpdate = false;
      battleMatMesh.updateMatrix();
      this.boardGroup.add(battleMatMesh);
    }

    // 4. Single InstancedMesh for ALL Tile Highlights + GPU-Instanced Blender Terrain Diorama Props!
    const hlGeo = new THREE.PlaneGeometry(0.90, 0.90);
    hlGeo.rotateX(-Math.PI / 2);
    const hlMat = new THREE.MeshBasicMaterial({
      color: '#ffffff',
      transparent: true,
      opacity: 0.40,
      side: THREE.DoubleSide,
      depthWrite: false,
    });
    const hlInst = new THREE.InstancedMesh(hlGeo, hlMat, state.width * state.height);
    // Pre-allocate instanceColor buffer once up front so per-tile coloring never triggers a shader recompile mid-game
    hlInst.setColorAt(0, new THREE.Color('#ffffff'));
    if (hlInst.instanceColor) hlInst.instanceColor.needsUpdate = true;
    hlInst.count = 0;
    hlInst.visible = false;
    hlInst.frustumCulled = false;
    this.overlayGroup.add(hlInst);
    this.highlightInstMesh = hlInst;
    this.highlightInstMat = hlMat;

    // Group identical terrain prop instances across legacy flat maps only (Full-3D Dioramas already sculpt all props!)
    if (!isDiorama) {
      const propPlacements = new Map<string, Array<{ x: number; z: number; rotY: number }>>();
      for (let y = 0; y < state.height; y++) {
        for (let x = 0; x < state.width; x++) {
          const tile = state.tiles[y][x];
          const resolvedProp = resolveTilePropMesh(state.mapId, tile.propVariant, x, y);
          if (!resolvedProp) continue;
          const pos = this.gridToWorld({ x, y }, 0);
          let list = propPlacements.get(resolvedProp.meshId);
          if (!list) {
            list = [];
            propPlacements.set(resolvedProp.meshId, list);
          }
          list.push({ x: pos.x, z: pos.z, rotY: resolvedProp.rotY });
        }
      }

      const instMat = new THREE.Matrix4();
      const localMat = new THREE.Matrix4();
      const qRot = new THREE.Quaternion();
      const vPos = new THREE.Vector3();
      const vOne = new THREE.Vector3(1, 1, 1);
      for (const [meshId, placements] of propPlacements.entries()) {
        const template = this.loadedModels.get(`./models/${meshId}.glb`);
        if (!template || placements.length === 0) continue;
        template.updateMatrixWorld(true);
        template.traverse((c) => {
          if (!(c as THREE.Mesh).isMesh) return;
          const srcMesh = c as THREE.Mesh;
          const inst = new THREE.InstancedMesh(srcMesh.geometry, srcMesh.material, placements.length);
          inst.castShadow = true;
          inst.receiveShadow = meshId.includes('_elev');
          localMat.copy(srcMesh.matrixWorld);
          for (let i = 0; i < placements.length; i++) {
            const pl = placements[i];
            qRot.setFromAxisAngle(this.tmpUp, pl.rotY);
            vPos.set(pl.x, 0, pl.z);
            instMat.compose(vPos, qRot, vOne).multiply(localMat);
            inst.setMatrixAt(i, instMat);
          }
          inst.instanceMatrix.needsUpdate = true;
          inst.computeBoundingSphere();
          inst.matrixAutoUpdate = false;
          inst.updateMatrix();
          this.boardGroup.add(inst);
        });
      }
    }

    // 5. Spawn All Articulated Living Miniatures on Hero-Tabletop Bases (UV-textured Medium-Res GLB + close-up LOD0!)
    const baseTemplate = this.loadedModels.get('./models/clix_base.glb');
    const tokenTemplate = this.loadedModels.get('./models/action_token.glb');
    this.currentBoardLod = 1;
    if (baseTemplate && tokenTemplate) {
      for (const fig of state.figures) {
        const bp = getBlueprint(fig);
        const medTemplate = this.loadedModels.get(this.getMedModelUrl(bp.id)) ?? null;
        const charTemplate = this.loadedModels.get(bp.modelFile) ?? null;
        if (!medTemplate && !charTemplate) continue;
        const rig = new MiniatureRig(fig, bp, baseTemplate, charTemplate, tokenTemplate, { medTemplate });
        const pos = this.gridToWorld(fig.pos, state.tiles[fig.pos.y][fig.pos.x].elevation);
        rig.root.position.copy(pos);
        rig.root.rotation.y = fig.facing;
        rig.root.visible = !fig.ko;
        this.figuresGroup.add(rig.root);
        this.rigs.set(fig.instanceId, rig);
      }
    }
    this.builtBoardSignature = nextSig;
    this.markShadowsDirty();
  }

  public resetCamera(): void {
    this.camOverride = null;
    if (this.showcaseBpId) {
      this.showcaseYaw = 0;
      this.showcasePitch = 0.16;
      this.showcaseDist = 8.4;
      this.showcasePanX = 0;
      this.showcasePanY = 0;
      this.showcasePanZ = 0;
      this.applyShowcaseCamera();
      return;
    }
    if (this.arenaPreviewPane) {
      this.arenaPreviewYaw = 0.28;
      this.arenaPreviewPitch = 0.66;
      this.arenaPreviewDist = this.getDefaultArenaPreviewDist();
      this.arenaPreviewPanX = 0;
      this.arenaPreviewPanZ = 0;
      this.applyArenaPreviewCamera();
      return;
    }
    this.camera.clearViewOffset();
    // Scale camera framing smoothly from compact 8x6 alleys up to XL 14x10 arenas (with extra margin for Full-3D diorama rims!)
    const rimPad = this.isDioramaBoard ? 1.8 : 0;
    const scale = Math.max((this.boardWidth + rimPad) / 10, (this.boardHeight + rimPad) / 8);
    this.camera.position.set(0, 9.6 * scale, 10.0 * scale);
    this.controls.target.set(0, 0.25, 0.55 * scale);
    this.controls.update();
  }

  private getDefaultArenaPreviewDist(): number {
    const w = Math.max(1, this.container.clientWidth);
    const paneW = this.arenaPreviewPane ? Math.max(300, this.arenaPreviewPane.width) : w;
    const widthFactor = Math.min(1.55, Math.max(1.0, (w * 0.72) / paneW));
    const rimPad = this.isDioramaBoard ? 1.8 : 0;
    const boardScale = Math.max((this.boardWidth + rimPad) / 10, (this.boardHeight + rimPad) / 8);
    return 14.6 * boardScale * widthFactor;
  }

  private applyShowcaseCamera(): void {
    const w = Math.max(1, this.container.clientWidth);
    const h = Math.max(1, this.container.clientHeight);
    const tx = this.showcasePanX;
    const ty = this.showcasePivotY + this.showcasePanY;
    const tz = this.showcasePanZ;
    const cp = Math.cos(this.showcasePitch);
    const ex = tx + this.showcaseDist * cp * Math.sin(this.showcaseYaw);
    const ey = ty + this.showcaseDist * Math.sin(this.showcasePitch);
    const ez = tz + this.showcaseDist * cp * Math.cos(this.showcaseYaw);
    this.camera.aspect = w / h;
    // Shift lens vertically so the true 3D orbit pivot stays centered in the open upper showcase window!
    const yOff = Math.round(h * (0.5 - this.showcaseCenterYRatio));
    this.camera.setViewOffset(w, h, 0, yOff, w, h);
    this.camera.position.set(ex, ey, ez);
    this.controls.target.set(tx, ty, tz);
    this.camera.lookAt(tx, ty, tz);
  }

  public setShowcaseView(yaw: number, pitch: number, dist: number, pivotY = 1.05, centerYRatio?: number): void {
    this.showcaseYaw = yaw;
    this.showcasePitch = pitch;
    this.showcaseDist = dist;
    this.showcasePivotY = pivotY;
    this.showcasePanX = 0;
    this.showcasePanY = 0;
    this.showcasePanZ = 0;
    if (centerYRatio !== undefined) this.showcaseCenterYRatio = centerYRatio;
    if (this.showcaseBpId) this.applyShowcaseCamera();
  }

  private applyArenaPreviewCamera(): void {
    if (!this.arenaPreviewPane) return;
    const w = Math.max(1, this.container.clientWidth);
    const h = Math.max(1, this.container.clientHeight);
    const pivotY = 0.22;
    const cp = Math.cos(this.arenaPreviewPitch);
    const ex = this.arenaPreviewPanX + this.arenaPreviewDist * cp * Math.sin(this.arenaPreviewYaw);
    const ey = pivotY + this.arenaPreviewDist * Math.sin(this.arenaPreviewPitch);
    const ez = this.arenaPreviewPanZ + this.arenaPreviewDist * cp * Math.cos(this.arenaPreviewYaw);
    this.camera.aspect = w / h;
    const xOff = Math.round(w * 0.5 - this.arenaPreviewPane.cx);
    const yOff = Math.round(h * 0.5 - this.arenaPreviewPane.cy);
    this.camera.setViewOffset(w, h, xOff, yOff, w, h);
    this.camera.position.set(ex, ey, ez);
    this.controls.target.set(this.arenaPreviewPanX, pivotY, this.arenaPreviewPanZ);
    this.clampCameraInsideLibrary(this.controls.target, this.camera.position);
    this.camera.lookAt(this.arenaPreviewPanX, pivotY, this.arenaPreviewPanZ);
  }

  public setShowcaseCenterYRatio(ratio: number): void {
    this.showcaseCenterYRatio = Math.max(0.18, Math.min(0.45, ratio));
    if (this.showcaseBpId) this.applyShowcaseCamera();
  }

  public setArenaPreviewFraming(
    pane: { cx: number; cy: number; width: number; height: number } | null,
    resetDist = false,
  ): void {
    this.arenaPreviewPane = pane;
    if (!pane) {
      if (!this.showcaseBpId) {
        this.controls.enabled = true;
        this.camera.clearViewOffset();
        this.camera.updateProjectionMatrix();
      }
      return;
    }
    this.controls.enabled = false;
    this.camOverride = null;
    if (resetDist) {
      this.arenaPreviewDist = this.getDefaultArenaPreviewDist();
      this.arenaPreviewPanX = 0;
      this.arenaPreviewPanZ = 0;
    }
    this.applyArenaPreviewCamera();
  }

  public orbitArenaPreview(deltaYaw: number, deltaPitch: number): void {
    this.arenaPreviewYaw += deltaYaw;
    this.arenaPreviewPitch = Math.max(0.24, Math.min(1.42, this.arenaPreviewPitch + deltaPitch));
    if (this.arenaPreviewPane) this.applyArenaPreviewCamera();
  }

  public panArenaPreview(dxPx: number, dyPx: number): void {
    const h = Math.max(200, this.container.clientHeight);
    const fovRad = (this.camera.fov * Math.PI) / 180;
    const unitsPerPx = (2 * this.arenaPreviewDist * Math.tan(fovRad * 0.5)) / h;
    const forwardScale = unitsPerPx / Math.max(0.38, Math.sin(this.arenaPreviewPitch));
    const rightX = Math.cos(this.arenaPreviewYaw);
    const rightZ = -Math.sin(this.arenaPreviewYaw);
    const fwdX = -Math.sin(this.arenaPreviewYaw);
    const fwdZ = -Math.cos(this.arenaPreviewYaw);
    const maxPanX = this.boardWidth * 0.6;
    const maxPanZ = this.boardHeight * 0.6;
    this.arenaPreviewPanX = THREE.MathUtils.clamp(
      this.arenaPreviewPanX - rightX * dxPx * unitsPerPx + fwdX * dyPx * forwardScale,
      -maxPanX,
      maxPanX,
    );
    this.arenaPreviewPanZ = THREE.MathUtils.clamp(
      this.arenaPreviewPanZ - rightZ * dxPx * unitsPerPx + fwdZ * dyPx * forwardScale,
      -maxPanZ,
      maxPanZ,
    );
    if (this.arenaPreviewPane) this.applyArenaPreviewCamera();
  }

  public zoomArenaPreview(deltaDist: number): void {
    const minD = 6.2;
    const maxD = this.libraryScenery.root.visible
      ? Math.max(36.0, this.getDefaultArenaPreviewDist() * 2.1)
      : Math.max(54.0, this.getDefaultArenaPreviewDist() * 2.5);
    this.arenaPreviewDist = Math.max(minD, Math.min(maxD, this.arenaPreviewDist + deltaDist));
    if (this.arenaPreviewPane) this.applyArenaPreviewCamera();
  }

  public getCameraState(): {
    tx: number;
    ty: number;
    tz: number;
    px: number;
    py: number;
    pz: number;
    dist: number;
  } {
    const t = this.controls.target;
    const p = this.camera.position;
    return { tx: t.x, ty: t.y, tz: t.z, px: p.x, py: p.y, pz: p.z, dist: p.distanceTo(t) };
  }

  public setMatchCameraPosition(px: number, py: number, pz: number, tx = 0, ty = 0.25, tz = 0): void {
    this.camOverride = null;
    this.camera.position.set(px, py, pz);
    this.controls.target.set(tx, ty, tz);
    this.controls.update();
  }

  /**
   * Enters or exits the pre-game Hero-Tabletop Showcase Turntable mode.
   * When blueprintId is set, displays the real sculpted 3D Hero-Tabletop miniature
   * centered in the upper stage directly above the fanned Hand of Hero-Tabletop Cards,
   * supporting free full-3D spherical orbit (yaw + pitch + zoom) and toggleable auto-rotate!
   */
  public setShowcaseModel(blueprintId: string | null): void {
    if (blueprintId === this.showcaseBpId) return;

    if (this.showcaseRig) {
      this.showcaseRig.root.visible = false;
      this.showcaseRig = null;
    }

    this.showcaseBpId = blueprintId;
    this.showcasePanX = 0;
    this.showcasePanY = 0;
    this.showcasePanZ = 0;

    if (!blueprintId) {
      this.showcaseGroup.visible = false;
      this.keyLight.castShadow = true;
      if (this.showcaseLight) this.showcaseLight.visible = false;
      if (this.showcaseFillLight) this.showcaseFillLight.visible = false;
      this.boardGroup.visible = true;
      this.overlayGroup.visible = true;
      this.figuresGroup.visible = true;
      this.fxGroup.visible = true;
      this.losGroup.visible = true;
      this.syncSceneryAppearance();
      this.markShadowsDirty();
      if (this.arenaPreviewPane) {
        this.controls.enabled = false;
        this.applyArenaPreviewCamera();
      } else {
        this.controls.enabled = true;
        this.camera.clearViewOffset();
        this.resetCamera();
      }
      return;
    }

    const bp = ROSTER[blueprintId];
    if (!bp) return;

    let rig = this.showcaseRigCache.get(blueprintId);
    if (!rig) {
      const baseTemplate = this.loadedModels.get('./models/clix_base.glb');
      const tokenTemplate = this.loadedModels.get('./models/action_token.glb');
      const charTemplate = this.loadedModels.get(bp.modelFile);
      if (!baseTemplate || !tokenTemplate || !charTemplate) return;

      const previewFig = {
        instanceId: `showcase_${blueprintId}`,
        blueprintId,
        name: bp.name,
        team: bp.team,
        pos: { x: 0, y: 0 },
        facing: 0,
        clickIndex: 0,
        ko: false,
        actionTokens: 0,
        actedThisTurn: false,
        freePowerUsedThisTurn: false,
        poisonUsedThisTurn: false,
      };

      rig = new MiniatureRig(previewFig, bp, baseTemplate, charTemplate, tokenTemplate, { isShowcase: true });
      rig.root.position.set(0, 0.01, 0);
      rig.root.scale.setScalar(1.02);
      rig.root.rotation.y = 0;
      this.showcaseGroup.add(rig.root);
      this.showcaseRigCache.set(blueprintId, rig);

      // Evict oldest cached showcase rig beyond 8 entries to keep GPU memory tight
      if (this.showcaseRigCache.size > 8) {
        const oldestKey = this.showcaseRigCache.keys().next().value;
        if (oldestKey && oldestKey !== blueprintId) {
          const oldRig = this.showcaseRigCache.get(oldestKey);
          if (oldRig) {
            this.showcaseGroup.remove(oldRig.root);
            oldRig.dispose();
          }
          this.showcaseRigCache.delete(oldestKey);
        }
      }
    } else {
      // Refresh LRU recency
      this.showcaseRigCache.delete(blueprintId);
      this.showcaseRigCache.set(blueprintId, rig);
    }

    rig.root.visible = true;
    this.showcaseRig = rig;

    if (this.showcaseRingMat) this.showcaseRingMat.color.set(bp.accentColor);
    if (this.showcaseLight) {
      this.showcaseLight.color.set(bp.accentColor);
      this.showcaseLight.visible = true;
    }
    if (this.showcaseFillLight) this.showcaseFillLight.visible = true;
    if (this.boardFillLight) this.boardFillLight.visible = false;

    this.boardGroup.visible = false;
    this.overlayGroup.visible = false;
    this.figuresGroup.visible = false;
    this.fxGroup.visible = false;
    this.losGroup.visible = false;
    this.showcaseGroup.visible = true;
    this.syncSceneryAppearance();
    this.keyLight.castShadow = false;
    this.controls.enabled = false;
    this.camOverride = null;
    this.applyShowcaseCamera();
  }

  public orbitShowcase(deltaYaw: number, deltaPitch: number): void {
    this.showcaseYaw += deltaYaw;
    this.showcasePitch = Math.max(-0.68, Math.min(1.42, this.showcasePitch + deltaPitch));
    if (this.showcaseBpId) this.applyShowcaseCamera();
  }

  public panShowcase(dxPx: number, dyPx: number): void {
    const h = Math.max(200, this.container.clientHeight);
    const fovRad = (this.camera.fov * Math.PI) / 180;
    const unitsPerPx = (2 * this.showcaseDist * Math.tan(fovRad * 0.5)) / h;
    const cp = Math.cos(this.showcasePitch);
    const sp = Math.sin(this.showcasePitch);
    const sy = Math.sin(this.showcaseYaw);
    const cy = Math.cos(this.showcaseYaw);
    const rightX = cy;
    const rightZ = -sy;
    const upX = -sp * sy;
    const upY = cp;
    const upZ = -sp * cy;
    this.showcasePanX = THREE.MathUtils.clamp(
      this.showcasePanX + (-rightX * dxPx + upX * dyPx) * unitsPerPx,
      -2.4,
      2.4,
    );
    this.showcasePanY = THREE.MathUtils.clamp(
      this.showcasePanY + upY * dyPx * unitsPerPx,
      -1.3,
      1.8,
    );
    this.showcasePanZ = THREE.MathUtils.clamp(
      this.showcasePanZ + (-rightZ * dxPx + upZ * dyPx) * unitsPerPx,
      -2.4,
      2.4,
    );
    if (this.showcaseBpId) this.applyShowcaseCamera();
  }

  public zoomShowcase(deltaDist: number): void {
    this.showcaseDist = Math.max(2.2, Math.min(15.0, this.showcaseDist + deltaDist));
    if (this.showcaseBpId) this.applyShowcaseCamera();
  }

  public setShowcaseAutoRotate(enabled: boolean): void {
    this.showcaseAutoRotate = enabled;
  }

  public getShowcaseState(): {
    blueprintId: string | null;
    angle: number;
    yaw: number;
    pitch: number;
    dist: number;
    autoRotate: boolean;
  } {
    return {
      blueprintId: this.showcaseBpId,
      angle: this.showcaseYaw,
      yaw: this.showcaseYaw,
      pitch: this.showcasePitch,
      dist: this.showcaseDist,
      autoRotate: this.showcaseAutoRotate,
    };
  }

  /** Read-only renderer telemetry for automated GPU/FPS benchmarks & QA verification */
  public getRenderStats(): {
    calls: number;
    triangles: number;
    programs: number;
    geometries: number;
    textures: number;
    activeLod: 0 | 1;
    shadowUpdates: number;
  } {
    const info = this.renderer.info;
    return {
      calls: info.render.calls,
      triangles: info.render.triangles,
      programs: info.programs ? info.programs.length : 0,
      geometries: info.memory.geometries,
      textures: info.memory.textures,
      activeLod: this.currentBoardLod,
      shadowUpdates: this.shadowUpdateCount,
    };
  }

  /** Read-only QA projection helper for automated visual/E2E click tests */
  public getQaViewport(): {
    rectW: number;
    rectH: number;
    canvasW: number;
    canvasH: number;
    dpr: number;
    glError: number;
    loadedModelCount: number;
    catalogModelCount: number;
  } {
    const dom = this.renderer.domElement;
    const rect = dom.getBoundingClientRect();
    const gl = this.renderer.getContext();
    return {
      rectW: rect.width,
      rectH: rect.height,
      canvasW: dom.width,
      canvasH: dom.height,
      dpr: this.renderer.getPixelRatio(),
      glError: gl.getError(),
      loadedModelCount: this.loadedModels.size,
      catalogModelCount: this.catalogUrls.length,
    };
  }

  public projectTileToClient(
    coord: GridCoord,
    part: 'top' | 'frontWall' | 'innerWall' = 'top',
  ): { clientX: number; clientY: number; sx: number; sy: number } | null {
    const tile = this.currentState?.tiles[coord.y]?.[coord.x];
    if (!tile) return null;
    const p = this.gridToWorld(coord, 0);
    let wx = p.x;
    const isRaised = tile.elevation > 0 && tile.terrain !== 'blocking';
    const tileElevY = isRaised ? this.getElevationY(tile.elevation) : 0;
    let wy = tileElevY;
    let wz = p.z;
    if (isRaised) {
      if (part === 'frontWall') {
        wy = tileElevY * 0.45;
        wz = p.z + 0.46;
      } else if (part === 'innerWall') {
        wy = tileElevY * 0.48;
        wx = coord.x < this.boardWidth / 2 ? p.x + 0.46 : p.x - 0.46;
      }
    }
    const v = new THREE.Vector3(wx, wy, wz).project(this.camera);
    if (v.z > 1) return null;
    const rect = this.renderer.domElement.getBoundingClientRect();
    const sx = (v.x * 0.5 + 0.5) * rect.width;
    const sy = (-v.y * 0.5 + 0.5) * rect.height;
    return { clientX: rect.left + sx, clientY: rect.top + sy, sx, sy };
  }

  public projectFigureToClient(
    figureId: string,
  ): { clientX: number; clientY: number; sx: number; sy: number } | null {
    const rig = this.rigs.get(figureId);
    if (!rig || !rig.root.visible) return null;
    const v = rig.getWorldChestPosition().project(this.camera);
    if (v.z > 1) return null;
    const rect = this.renderer.domElement.getBoundingClientRect();
    const sx = (v.x * 0.5 + 0.5) * rect.width;
    const sy = (-v.y * 0.5 + 0.5) * rect.height;
    return { clientX: rect.left + sx, clientY: rect.top + sy, sx, sy };
  }

  public syncFiguresFromState(state: GameState): void {
    this.currentState = state;
    for (const fig of state.figures) {
      const rig = this.rigs.get(fig.instanceId);
      if (!rig) continue;
      const mods: BaseDialModifiers = {};
      for (const m of state.modifiers) {
        if (m.targetId !== fig.instanceId) continue;
        if (m.stat === 'speed') mods.speedDelta = (mods.speedDelta ?? 0) + m.delta;
        else if (m.stat === 'attack') mods.attackDelta = (mods.attackDelta ?? 0) + m.delta;
        else if (m.stat === 'defense') mods.defenseDelta = (mods.defenseDelta ?? 0) + m.delta;
        else if (m.stat === 'damage') mods.damageDelta = (mods.damageDelta ?? 0) + m.delta;
      }
      const ow = state.outwits.find((o) => o.targetId === fig.instanceId);
      if (ow) mods.outwittedPower = ow.powerId;
      rig.syncDialInstant(fig.clickIndex, fig.ko, mods);
      rig.syncActionTokens(fig.actionTokens, false);
      if (!fig.ko) {
        rig.root.visible = true;
        const elev = state.tiles[fig.pos.y][fig.pos.x].elevation;
        rig.root.position.copy(this.gridToWorld(fig.pos, elev));
        rig.root.rotation.y = fig.facing;
      }
    }
    this.markShadowsDirty();
  }

  public setSelectedFigure(figureId: string | null): void {
    for (const [id, rig] of this.rigs.entries()) {
      rig.isSelected = id === figureId;
    }
  }

  public setTargetHighlights(targetIds: string[], colorHex = '#ef4444'): void {
    const set = new Set(targetIds);
    for (const [id, rig] of this.rigs.entries()) {
      rig.setTargetHighlight(set.has(id), colorHex);
    }
  }

  private readonly tmpHighlightColor = new THREE.Color();

  public showTileHighlights(coords: GridCoord[], colorHex: string, opacity = 0.36): void {
    this.showColoredTileHighlights(
      coords.map((coord) => ({ coord, color: colorHex })),
      opacity,
    );
  }

  public showColoredTileHighlights(
    items: Array<{ coord: GridCoord; color: string }>,
    opacity = 0.44,
  ): void {
    this.clearHighlights();
    if (!this.highlightInstMesh || !this.highlightInstMat || items.length === 0) return;
    this.highlightInstMat.color.set('#ffffff');
    this.highlightInstMat.opacity = opacity;
    this.tmpQuat.identity();
    let idx = 0;
    for (const item of items) {
      const c = item.coord;
      const tile = this.currentState?.tiles[c.y]?.[c.x];
      if (!tile) continue;
      const isElev = tile.elevation > 0 && tile.terrain !== 'blocking';
      const pos = this.gridToWorld(c, isElev ? tile.elevation : 0);
      this.tmpPos.set(pos.x, pos.y + 0.022, pos.z);
      this.tmpMatrix.compose(this.tmpPos, this.tmpQuat, this.tmpScale);
      this.highlightInstMesh.setMatrixAt(idx, this.tmpMatrix);
      this.tmpHighlightColor.set(item.color);
      this.highlightInstMesh.setColorAt(idx, this.tmpHighlightColor);
      idx++;
      this.highlightedTileKeys.add(`${c.x},${c.y}`);
    }
    this.highlightInstMesh.count = idx;
    this.highlightInstMesh.instanceMatrix.needsUpdate = true;
    if (this.highlightInstMesh.instanceColor) this.highlightInstMesh.instanceColor.needsUpdate = true;
    this.highlightInstMesh.visible = idx > 0;
  }

  public clearHighlights(): void {
    this.highlightedTileKeys.clear();
    this.hoverTileMesh.visible = false;
    if (this.highlightInstMesh) {
      this.highlightInstMesh.count = 0;
      this.highlightInstMesh.visible = false;
    }
    this.clearPathPreview();
  }

  public showPathPreview(path: GridCoord[] | null, colorHex = '#38bdf8'): void {
    this.clearPathPreview();
    if (!path || path.length < 2) return;
    const matKey = `path_${colorHex}`;
    let mat = this.vfxMatCache.get(matKey) as THREE.MeshBasicMaterial | undefined;
    if (!mat) {
      mat = new THREE.MeshBasicMaterial({ color: colorHex, transparent: true, opacity: 0.85 });
      this.vfxMatCache.set(matKey, mat);
    }

    for (let i = 1; i < path.length; i++) {
      const c = path[i];
      const elev = this.getTileElevation(c);
      const pos = this.gridToWorld(c, elev);
      const dot = new THREE.Mesh(this.sharedPathDotGeo, mat);
      dot.rotation.x = -Math.PI / 2;
      dot.position.set(pos.x, pos.y + 0.032, pos.z);
      this.overlayGroup.add(dot);
      this.pathMarkers.push(dot);
    }
  }

  public clearPathPreview(): void {
    for (const m of this.pathMarkers) {
      this.overlayGroup.remove(m);
    }
    this.pathMarkers.length = 0;
  }

  /** Renders live 3D Line-of-Sight laser sightline between attacker and target */
  public showLineOfSight(
    state: GameState,
    fromId: string,
    toId: string,
    mode: 'ranged' | 'support' = 'ranged',
  ): void {
    this.clearLoS();
    const fromFig = getFigure(state, fromId);
    const toFig = getFigure(state, toId);
    const fromRig = this.rigs.get(fromId);
    const toRig = this.rigs.get(toId);
    if (!fromFig || !toFig || !fromRig || !toRig) return;

    const los = evaluateTargetLoS(state, fromFig, toFig, mode);
    const color = !los.clear ? '#ef4444' : los.hindered ? '#f59e0b' : '#22c55e';

    const start = fromRig.getWorldChestPosition();
    const end = toRig.getWorldChestPosition();
    const dir = new THREE.Vector3().subVectors(end, start);
    const dist = dir.length();

    const beamGeo = new THREE.CylinderGeometry(0.022, 0.022, dist, 8);
    const beamMat = new THREE.MeshBasicMaterial({
      color,
      transparent: true,
      opacity: 0.82,
    });
    const beam = new THREE.Mesh(beamGeo, beamMat);
    beam.position.copy(start).addScaledVector(dir, 0.5);
    beam.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.clone().normalize());
    this.losGroup.add(beam);
  }

  /** Renders live 3D preview sightlines from a candidate Charge / Running Shot landing square to attackable foes */
  public showPreviewSightlines(
    fromCoord: GridCoord,
    targets: Array<{ targetId: string; hindered: boolean }>,
  ): void {
    this.clearLoS();
    if (targets.length === 0) return;
    const fromElev = this.getTileElevation(fromCoord);
    const start = this.gridToWorld(fromCoord, fromElev);
    start.y += 0.78;

    for (const t of targets) {
      const toRig = this.rigs.get(t.targetId);
      if (!toRig) continue;
      const end = toRig.getWorldChestPosition();
      const dir = new THREE.Vector3().subVectors(end, start);
      const dist = dir.length();
      if (dist < 0.05) continue;

      const color = t.hindered ? '#f59e0b' : '#22c55e';
      const beamGeo = new THREE.CylinderGeometry(0.018, 0.018, dist, 8);
      const beamMat = new THREE.MeshBasicMaterial({
        color,
        transparent: true,
        opacity: 0.76,
      });
      const beam = new THREE.Mesh(beamGeo, beamMat);
      beam.position.copy(start).addScaledVector(dir, 0.5);
      beam.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), dir.clone().normalize());
      this.losGroup.add(beam);
    }
  }

  public clearLoS(): void {
    while (this.losGroup.children.length > 0) {
      const child = this.losGroup.children[0] as THREE.Mesh;
      this.losGroup.remove(child);
      child.geometry?.dispose();
      if (!Array.isArray(child.material)) child.material?.dispose();
    }
  }

  public projectToScreen(worldPos: THREE.Vector3): { x: number; y: number } {
    const v = worldPos.clone().project(this.camera);
    const rect = this.renderer.domElement.getBoundingClientRect();
    return {
      x: ((v.x + 1) / 2) * rect.width,
      y: ((-v.y + 1) / 2) * rect.height,
    };
  }

  private emitCallout(worldPos: THREE.Vector3, text: string, color: string, big = false): void {
    this.onFloatingCallout?.({ worldPos: worldPos.clone(), text, color, big });
  }

  // ---------------------------------------------------------------------------
  // VFX Spawners (Sparks, Shockwaves, Projectiles & Wizard's Chess Shatter Shards!)
  // ---------------------------------------------------------------------------

  private spawnSparks(origin: THREE.Vector3, colors: string[], count = 16, speed = 3.6, size = 0.055): void {
    const scaleRatio = size / 0.055;
    for (let i = 0; i < count; i++) {
      const color = colors[i % colors.length];
      const matKey = `spark_${color}`;
      let mat = this.vfxMatCache.get(matKey) as THREE.MeshStandardMaterial | undefined;
      if (!mat) {
        mat = new THREE.MeshStandardMaterial({
          color,
          emissive: color,
          emissiveIntensity: 0.8,
          roughness: 0.3,
        });
        this.vfxMatCache.set(matKey, mat);
      }
      const mesh = new THREE.Mesh(this.sharedSparkGeo, mat);
      mesh.scale.setScalar(scaleRatio);
      mesh.position.copy(origin);
      this.fxGroup.add(mesh);

      const theta = Math.random() * Math.PI * 2;
      const spd = (0.35 + Math.random() * 0.85) * speed;
      this.particles.push({
        mesh,
        vel: new THREE.Vector3(Math.cos(theta) * spd, 1.4 + Math.random() * 2.6, Math.sin(theta) * spd),
        rotVel: new THREE.Vector3(Math.random() * 12, Math.random() * 12, Math.random() * 12),
        life: 0,
        maxLife: 0.55 + Math.random() * 0.45,
        gravity: 9.2,
        bounceFloor: 0.04,
        scaleDecay: true,
      });
    }
  }

  /** Wizard's Chess shattered painted-resin debris chunks bouncing across the tabletop! */
  private spawnShatterDebris(origin: THREE.Vector3, palette: string[], floorY: number): void {
    for (let i = 0; i < 24; i++) {
      const geo = this.sharedDebrisGeos[i % this.sharedDebrisGeos.length];
      const color = palette[i % palette.length];
      const matKey = `debris_${color}`;
      let mat = this.vfxMatCache.get(matKey) as THREE.MeshStandardMaterial | undefined;
      if (!mat) {
        mat = new THREE.MeshStandardMaterial({
          color,
          roughness: 0.34,
          metalness: 0.25,
        });
        this.vfxMatCache.set(matKey, mat);
      }
      const mesh = new THREE.Mesh(geo, mat);
      mesh.castShadow = false;
      mesh.position.copy(origin).add(
        new THREE.Vector3((Math.random() - 0.5) * 0.35, Math.random() * 0.65, (Math.random() - 0.5) * 0.35),
      );
      this.fxGroup.add(mesh);

      const angle = Math.random() * Math.PI * 2;
      const speed = 1.6 + Math.random() * 3.8;
      this.particles.push({
        mesh,
        vel: new THREE.Vector3(Math.cos(angle) * speed, 2.2 + Math.random() * 3.6, Math.sin(angle) * speed),
        rotVel: new THREE.Vector3((Math.random() - 0.5) * 16, (Math.random() - 0.5) * 16, (Math.random() - 0.5) * 16),
        life: 0,
        maxLife: 1.85 + Math.random() * 0.9,
        gravity: 11.5,
        bounceFloor: floorY + 0.05,
        scaleDecay: true,
      });
    }
  }

  private spawnShockwave(origin: THREE.Vector3, colorHex: string, maxScale = 1.8, duration = 0.42): void {
    const mat = new THREE.MeshBasicMaterial({
      color: colorHex,
      transparent: true,
      opacity: 0.92,
      side: THREE.DoubleSide,
    });
    const mesh = new THREE.Mesh(this.sharedShockwaveGeo, mat);
    mesh.rotation.x = -Math.PI / 2;
    mesh.position.copy(origin);
    mesh.position.y += 0.06;
    this.fxGroup.add(mesh);
    this.rings.push({ mesh, life: 0, maxLife: duration, maxScale });
  }

  private spawnMetallicShrapnel(origin: THREE.Vector3, count = 18): void {
    const steelColors = ['#e2e8f0', '#94a3b8', '#cbd5e1', '#d946ef', '#dc2626'];
    for (let i = 0; i < count; i++) {
      const geo = this.sharedShrapnelGeos[i % this.sharedShrapnelGeos.length];
      const isEnergy = i % 5 >= 3;
      const color = steelColors[i % steelColors.length];
      const matKey = `shrap_${color}_${isEnergy ? 1 : 0}`;
      let mat = this.vfxMatCache.get(matKey) as THREE.MeshStandardMaterial | undefined;
      if (!mat) {
        mat = new THREE.MeshStandardMaterial({
          color,
          metalness: isEnergy ? 0.35 : 0.92,
          roughness: isEnergy ? 0.25 : 0.18,
          emissive: isEnergy ? color : '#475569',
          emissiveIntensity: isEnergy ? 1.1 : 0.2,
        });
        this.vfxMatCache.set(matKey, mat);
      }
      const mesh = new THREE.Mesh(geo, mat);
      mesh.position.copy(origin);
      this.fxGroup.add(mesh);

      const angle = Math.random() * Math.PI * 2;
      const spd = 2.2 + Math.random() * 4.2;
      this.particles.push({
        mesh,
        vel: new THREE.Vector3(Math.cos(angle) * spd, 1.8 + Math.random() * 3.0, Math.sin(angle) * spd),
        rotVel: new THREE.Vector3((Math.random() - 0.5) * 20, (Math.random() - 0.5) * 20, (Math.random() - 0.5) * 20),
        life: 0,
        maxLife: 0.75 + Math.random() * 0.45,
        gravity: 9.8,
        bounceFloor: 0.05,
        scaleDecay: true,
      });
    }
  }

  /** Creates a jagged 3D lightning bolt (outer glow + bright core + branching forks + light flash). */
  private spawnLightningBolt(
    start: THREE.Vector3,
    end: THREE.Vector3,
    colorHex: string,
    coreHex = '#ffffff',
    opts?: { segments?: number; jitter?: number; radius?: number; forks?: number; duration?: number; flashLight?: boolean },
  ): void {
    const segments = opts?.segments ?? 10;
    const jitter = opts?.jitter ?? 0.28;
    const radius = opts?.radius ?? 0.045;
    const forks = opts?.forks ?? 2;
    const duration = opts?.duration ?? 0.42;

    const group = new THREE.Group();
    const dir = new THREE.Vector3().subVectors(end, start);
    const len = Math.max(0.01, dir.length());
    const up = dir.clone().normalize();
    const perpA = new THREE.Vector3(1, 0, 0);
    if (Math.abs(up.dot(perpA)) > 0.9) perpA.set(0, 0, 1);
    perpA.crossVectors(up, perpA).normalize();
    const perpB = new THREE.Vector3().crossVectors(up, perpA).normalize();

    const buildJaggedPoints = (p0: THREE.Vector3, p1: THREE.Vector3, segs: number, jit: number): THREE.Vector3[] => {
      const pts: THREE.Vector3[] = [p0.clone()];
      for (let i = 1; i < segs; i++) {
        const frac = i / segs;
        const p = new THREE.Vector3().lerpVectors(p0, p1, frac);
        const envelope = Math.sin(frac * Math.PI);
        p.addScaledVector(perpA, (Math.random() - 0.5) * 2 * jit * envelope);
        p.addScaledVector(perpB, (Math.random() - 0.5) * 2 * jit * envelope);
        pts.push(p);
      }
      pts.push(p1.clone());
      return pts;
    };

    const outerMat = new THREE.MeshBasicMaterial({
      color: colorHex,
      transparent: true,
      opacity: 0.85,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });
    const coreMat = new THREE.MeshBasicMaterial({
      color: coreHex,
      transparent: true,
      opacity: 1.0,
      blending: THREE.AdditiveBlending,
      depthWrite: false,
    });

    const mainPts = buildJaggedPoints(start, end, segments, jitter);
    const mainCurve = new THREE.CatmullRomCurve3(mainPts, false, 'centripetal', 0.15);
    const mainOuter = new THREE.Mesh(new THREE.TubeGeometry(mainCurve, segments * 2, radius, 6, false), outerMat);
    const mainCore = new THREE.Mesh(new THREE.TubeGeometry(mainCurve, segments * 2, radius * 0.42, 6, false), coreMat);
    group.add(mainOuter, mainCore);

    for (let f = 0; f < forks; f++) {
      const branchIdx = Math.max(1, Math.min(mainPts.length - 2, Math.floor(mainPts.length * (0.28 + f * 0.24))));
      const branchStart = mainPts[branchIdx];
      const branchEnd = branchStart
        .clone()
        .addScaledVector(up, len * (0.18 + Math.random() * 0.18))
        .addScaledVector(perpA, (Math.random() - 0.5) * 2 * Math.max(0.5, jitter * 3.0))
        .addScaledVector(perpB, (Math.random() - 0.5) * 2 * Math.max(0.5, jitter * 3.0));
      const fPts = buildJaggedPoints(branchStart, branchEnd, 5, jitter * 0.65);
      const fCurve = new THREE.CatmullRomCurve3(fPts, false, 'centripetal', 0.15);
      group.add(
        new THREE.Mesh(new THREE.TubeGeometry(fCurve, 10, radius * 0.55, 5, false), outerMat),
        new THREE.Mesh(new THREE.TubeGeometry(fCurve, 10, radius * 0.22, 5, false), coreMat),
      );
    }

    const useFlash = opts?.flashLight !== false;
    if (useFlash) {
      this.vfxFlashLight.color.set(colorHex);
      this.vfxFlashLight.position.copy(end).add(new THREE.Vector3(0, 0.6, 0));
      this.vfxFlashLight.intensity = 6.5;
      this.vfxFlashOwner = group;
    }

    this.fxGroup.add(group);
    this.timedFx.push({
      obj: group,
      life: 0,
      maxLife: duration,
      onUpdate: (t) => {
        const flicker = 0.72 + Math.sin(t * 58) * 0.28;
        const fade = Math.pow(1 - t, 1.35);
        outerMat.opacity = 0.88 * fade * flicker;
        coreMat.opacity = 1.0 * fade;
        if (useFlash && this.vfxFlashOwner === group) {
          this.vfxFlashLight.intensity = t >= 0.99 ? 0 : 6.5 * fade * flicker;
        }
      },
    });
  }

  /** Thor: Overhead jagged blue sky-to-ground Lightning Bolt crashing down onto target! */
  private spawnSkyLightningStrike(targetWorldPos: THREE.Vector3, intense = false): void {
    const skyOrigin = new THREE.Vector3(
      targetWorldPos.x + (Math.random() - 0.5) * 0.9,
      targetWorldPos.y + 7.4,
      targetWorldPos.z + (Math.random() - 0.5) * 0.9,
    );
    this.spawnLightningBolt(skyOrigin, targetWorldPos, '#38bdf8', '#ffffff', {
      segments: 13,
      jitter: intense ? 0.52 : 0.42,
      radius: intense ? 0.085 : 0.065,
      forks: intense ? 4 : 3,
      duration: 0.48,
      flashLight: true,
    });
    // Secondary twin crackling sky-arc
    const skyOrigin2 = skyOrigin.clone().add(new THREE.Vector3((Math.random() - 0.5) * 1.1, 0, (Math.random() - 0.5) * 1.1));
    this.spawnLightningBolt(skyOrigin2, targetWorldPos.clone().add(new THREE.Vector3(0, 0.35, 0)), '#60a5fa', '#e0f2fe', {
      segments: 10,
      jitter: 0.34,
      radius: 0.036,
      forks: 1,
      duration: 0.36,
      flashLight: false,
    });
    this.spawnShockwave(targetWorldPos, '#38bdf8', intense ? 2.6 : 1.85, 0.48);
    this.spawnSparks(targetWorldPos.clone().add(new THREE.Vector3(0, 0.45, 0)), ['#38bdf8', '#93c5fd', '#ffffff', '#facc15'], intense ? 30 : 22, 4.8);
  }

  /** Spider-Man: Bright white 3D Web-Line strands shooting across the board + web-splat burst! */
  private spawnWebLines(
    leftStart: THREE.Vector3,
    rightStart: THREE.Vector3,
    end: THREE.Vector3,
    hit: boolean,
  ): Promise<void> {
    return new Promise((resolve) => {
      const group = new THREE.Group();
      const webMat = new THREE.MeshBasicMaterial({
        color: '#f8fafc',
        transparent: true,
        opacity: 0.96,
      });
      const sheenMat = new THREE.MeshBasicMaterial({
        color: '#e2e8f0',
        transparent: true,
        opacity: 0.72,
      });

      const makeStrand = (p0: THREE.Vector3, p1: THREE.Vector3, amp: number, phase: number, rad: number) => {
        const pts: THREE.Vector3[] = [];
        const steps = 12;
        const side = new THREE.Vector3(-(p1.z - p0.z), 0, p1.x - p0.x).normalize();
        for (let i = 0; i <= steps; i++) {
          const frac = i / steps;
          const p = new THREE.Vector3().lerpVectors(p0, p1, frac);
          const wave = Math.sin(frac * Math.PI * 3 + phase) * amp * Math.sin(frac * Math.PI);
          p.addScaledVector(side, wave);
          p.y += Math.sin(frac * Math.PI) * 0.08;
          pts.push(p);
        }
        const curve = new THREE.CatmullRomCurve3(pts);
        return new THREE.Mesh(new THREE.TubeGeometry(curve, 18, rad, 6, false), rad > 0.017 ? webMat : sheenMat);
      };

      const strand1 = makeStrand(rightStart, end, 0.06, 0, 0.022);
      const strand2 = makeStrand(leftStart, end.clone().add(new THREE.Vector3(0, 0.10, 0)), 0.075, 1.7, 0.018);
      const strand3 = makeStrand(rightStart, end.clone().add(new THREE.Vector3(0, -0.09, 0)), 0.05, 3.1, 0.013);
      group.add(strand1, strand2, strand3);

      // Web-splat radial burst around impact point when hit!
      const splatGroup = new THREE.Group();
      splatGroup.position.copy(end);
      splatGroup.lookAt(leftStart);
      splatGroup.visible = false;
      const ringGeo1 = new THREE.RingGeometry(0.14, 0.175, 12);
      const ringGeo2 = new THREE.RingGeometry(0.27, 0.30, 12);
      const webRing1 = new THREE.Mesh(ringGeo1, webMat);
      const webRing2 = new THREE.Mesh(ringGeo2, sheenMat);
      splatGroup.add(webRing1, webRing2);
      for (let i = 0; i < 6; i++) {
        const spoke = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.68, 5), webMat);
        spoke.rotation.z = (i * Math.PI) / 6;
        splatGroup.add(spoke);
      }
      group.add(splatGroup);

      this.fxGroup.add(group);
      let resolved = false;
      this.timedFx.push({
        obj: group,
        life: 0,
        maxLife: 0.46,
        onUpdate: (t) => {
          if (t >= 0.42 && !resolved) {
            resolved = true;
            if (hit) {
              splatGroup.visible = true;
              this.spawnSparks(end, ['#ffffff', '#e2e8f0', '#dc2626'], 16, 3.4, 0.045);
              this.spawnShockwave(new THREE.Vector3(end.x, end.y - 0.72, end.z), '#f8fafc', 1.35, 0.38);
            }
            resolve();
          }
          if (t > 0.55) {
            const fade = 1 - (t - 0.55) / 0.45;
            webMat.opacity = Math.max(0, 0.96 * fade);
            sheenMat.opacity = Math.max(0, 0.72 * fade);
          }
        },
      });
    });
  }

  /** Spider-Man: Overhead bright white web-swing anchor line during acrobatic Leap/Climb! */
  private spawnWebSwingLine(start: THREE.Vector3, end: THREE.Vector3, durationSec = 0.42): void {
    const midAnchor = new THREE.Vector3((start.x + end.x) * 0.5, Math.max(start.y, end.y) + 4.8, (start.z + end.z) * 0.5);
    const mat = new THREE.MeshBasicMaterial({ color: '#f8fafc', transparent: true, opacity: 0.9 });
    const geo = new THREE.CylinderGeometry(0.014, 0.014, 1, 6);
    const mesh = new THREE.Mesh(geo, mat);
    this.fxGroup.add(mesh);

    const curPos = new THREE.Vector3();
    const dir = new THREE.Vector3();
    const upAxis = new THREE.Vector3(0, 1, 0);
    const peak = Math.max(start.y, end.y) + 1.25;

    this.timedFx.push({
      obj: mesh,
      life: 0,
      maxLife: durationSec,
      onUpdate: (t) => {
        curPos.lerpVectors(start, end, t);
        curPos.y = THREE.MathUtils.lerp(start.y, end.y, t) + Math.sin(t * Math.PI) * (peak - Math.min(start.y, end.y)) + 0.65;
        dir.subVectors(midAnchor, curPos);
        const len = Math.max(0.05, dir.length());
        mesh.position.copy(curPos).addScaledVector(dir, 0.5);
        mesh.scale.set(1, len, 1);
        mesh.quaternion.setFromUnitVectors(upAxis, dir.normalize());
        mat.opacity = t > 0.8 ? (1 - (t - 0.8) / 0.2) * 0.9 : 0.9;
      },
    });
  }

  /** Iron Man: Twin crackling electric-cyan Repulsor Beams + golden-white Unibeam blast! */
  private spawnRepulsorAndUnibeam(
    leftStart: THREE.Vector3,
    rightStart: THREE.Vector3,
    chestStart: THREE.Vector3,
    end: THREE.Vector3,
    hit: boolean,
  ): Promise<void> {
    return new Promise((resolve) => {
      const group = new THREE.Group();
      const upAxis = new THREE.Vector3(0, 1, 0);

      const addBeam = (p0: THREE.Vector3, p1: THREE.Vector3, outerHex: string, coreHex: string, radius: number) => {
        const dir = new THREE.Vector3().subVectors(p1, p0);
        const dist = Math.max(0.05, dir.length());
        const quat = new THREE.Quaternion().setFromUnitVectors(upAxis, dir.clone().normalize());
        const mid = p0.clone().addScaledVector(dir, 0.5);

        const outerMat = new THREE.MeshBasicMaterial({
          color: outerHex,
          transparent: true,
          opacity: 0.72,
          blending: THREE.AdditiveBlending,
          depthWrite: false,
        });
        const coreMat = new THREE.MeshBasicMaterial({
          color: coreHex,
          transparent: true,
          opacity: 0.98,
          blending: THREE.AdditiveBlending,
          depthWrite: false,
        });
        const outer = new THREE.Mesh(new THREE.CylinderGeometry(radius, radius * 1.15, dist, 10), outerMat);
        outer.position.copy(mid);
        outer.quaternion.copy(quat);

        const core = new THREE.Mesh(new THREE.CylinderGeometry(radius * 0.42, radius * 0.42, dist, 8), coreMat);
        core.position.copy(mid);
        core.quaternion.copy(quat);

        group.add(outer, core);
        return { outer, core, outerMat, coreMat };
      };

      // Twin cyan palm repulsors + central golden chest Unibeam!
      const bLeft = addBeam(leftStart, end, '#22d3ee', '#ffffff', 0.052);
      const bRight = addBeam(rightStart, end, '#22d3ee', '#ffffff', 0.052);
      const bUni = addBeam(chestStart, end, '#facc15', '#fef9c3', 0.075);

      // Crackling electric-cyan energy arc spiraling along the Unibeam
      this.spawnLightningBolt(chestStart, end, '#22d3ee', '#fef08a', {
        segments: 9,
        jitter: 0.16,
        radius: 0.025,
        forks: 1,
        duration: 0.34,
        flashLight: true,
      });

      this.fxGroup.add(group);
      let resolved = false;
      this.timedFx.push({
        obj: group,
        life: 0,
        maxLife: 0.38,
        onUpdate: (t) => {
          if (t >= 0.48 && !resolved) {
            resolved = true;
            if (hit) {
              this.spawnSparks(end, ['#22d3ee', '#facc15', '#ffffff'], 24, 4.5);
              this.spawnShockwave(new THREE.Vector3(end.x, end.y - 0.72, end.z), '#22d3ee', 1.75, 0.44);
            } else {
              this.spawnSparks(end, ['#22d3ee', '#facc15'], 10, 2.5, 0.04);
            }
            resolve();
          }
          const pulse = 1.0 + Math.sin(t * 48) * 0.2;
          const fade = t < 0.35 ? 1 : Math.max(0, 1 - (t - 0.35) / 0.65);
          for (const b of [bLeft, bRight, bUni]) {
            b.outerMat.opacity = 0.72 * fade;
            b.coreMat.opacity = 0.98 * fade;
            b.outer.scale.set(pulse * fade, 1, pulse * fade);
          }
        },
      });
    });
  }

  /** Doctor Doom: Crackling emerald-gold mystic lightning arcs + arcane rune sigil! */
  private spawnDoomMysticArcs(
    leftStart: THREE.Vector3,
    rightStart: THREE.Vector3,
    end: THREE.Vector3,
    hit: boolean,
  ): Promise<void> {
    return new Promise((resolve) => {
      // Spinning emerald-gold mystic rune ring in front of Doom
      const sigilGroup = new THREE.Group();
      const midStart = new THREE.Vector3().addVectors(leftStart, rightStart).multiplyScalar(0.5);
      sigilGroup.position.copy(midStart);
      sigilGroup.lookAt(end);

      const sigilMat1 = new THREE.MeshBasicMaterial({
        color: '#22c55e',
        transparent: true,
        opacity: 0.92,
        side: THREE.DoubleSide,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      });
      const sigilMat2 = new THREE.MeshBasicMaterial({
        color: '#facc15',
        transparent: true,
        opacity: 0.88,
        side: THREE.DoubleSide,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      });
      const outerRing = new THREE.Mesh(new THREE.RingGeometry(0.24, 0.29, 6), sigilMat1);
      const innerRing = new THREE.Mesh(new THREE.RingGeometry(0.14, 0.18, 6), sigilMat2);
      sigilGroup.add(outerRing, innerRing);
      this.fxGroup.add(sigilGroup);

      // Intertwined emerald & gold mystic lightning arcs!
      this.spawnLightningBolt(leftStart, end, '#22c55e', '#dcfce7', {
        segments: 10,
        jitter: 0.26,
        radius: 0.048,
        forks: 2,
        duration: 0.42,
        flashLight: true,
      });
      this.spawnLightningBolt(rightStart, end, '#10b981', '#fef08a', {
        segments: 10,
        jitter: 0.28,
        radius: 0.044,
        forks: 2,
        duration: 0.42,
        flashLight: false,
      });
      this.spawnLightningBolt(midStart, end, '#facc15', '#ffffff', {
        segments: 8,
        jitter: 0.16,
        radius: 0.028,
        forks: 1,
        duration: 0.36,
        flashLight: false,
      });

      let resolved = false;
      this.timedFx.push({
        obj: sigilGroup,
        life: 0,
        maxLife: 0.44,
        onUpdate: (t, dt) => {
          outerRing.rotation.z += dt * 7.5;
          innerRing.rotation.z -= dt * 10.0;
          const fade = 1 - t;
          sigilMat1.opacity = 0.92 * fade;
          sigilMat2.opacity = 0.88 * fade;
          if (t >= 0.45 && !resolved) {
            resolved = true;
            if (hit) {
              this.spawnSparks(end, ['#22c55e', '#facc15', '#dcfce7'], 24, 4.4);
              this.spawnShockwave(new THREE.Vector3(end.x, end.y - 0.72, end.z), '#22c55e', 1.7, 0.45);
            } else {
              this.spawnSparks(end, ['#22c55e', '#facc15'], 10, 2.4, 0.04);
            }
            resolve();
          }
        },
      });
    });
  }

  /** Magneto: Swirling magenta magnetic vortex rings + metallic shrapnel sparks! */
  private spawnMagneticVortex(center: THREE.Vector3, maxScale = 1.6, duration = 0.56): void {
    const group = new THREE.Group();
    group.position.copy(center);

    const ringSpecs: Array<{ color: string; r: number; tube: number; rx: number; ry: number; rz: number; spinX: number; spinY: number }> = [
      { color: '#d946ef', r: 0.42, tube: 0.036, rx: 0.6, ry: 0.2, rz: 0, spinX: 6.5, spinY: 9.0 },
      { color: '#a855f7', r: 0.56, tube: 0.032, rx: -0.5, ry: 0.8, rz: 0.4, spinX: -8.0, spinY: 7.5 },
      { color: '#dc2626', r: 0.32, tube: 0.028, rx: 1.2, ry: -0.4, rz: 0.2, spinX: 9.5, spinY: -8.5 },
      { color: '#f0abfc', r: 0.68, tube: 0.022, rx: 0.2, ry: 0.3, rz: 1.1, spinX: -5.5, spinY: -10.0 },
    ];

    const ringEntries = ringSpecs.map((sp) => {
      const mat = new THREE.MeshBasicMaterial({
        color: sp.color,
        transparent: true,
        opacity: 0.9,
        blending: THREE.AdditiveBlending,
        depthWrite: false,
      });
      const mesh = new THREE.Mesh(new THREE.TorusGeometry(sp.r, sp.tube, 8, 28), mat);
      mesh.rotation.set(sp.rx, sp.ry, sp.rz);
      group.add(mesh);
      return { mesh, mat, spinX: sp.spinX, spinY: sp.spinY };
    });

    this.fxGroup.add(group);
    this.timedFx.push({
      obj: group,
      life: 0,
      maxLife: duration,
      onUpdate: (t, dt) => {
        const s = 0.35 + Math.sin(t * Math.PI * 0.72) * maxScale;
        group.scale.setScalar(s);
        const fade = t < 0.5 ? 1 : Math.max(0, 1 - (t - 0.5) / 0.5);
        for (const r of ringEntries) {
          r.mesh.rotation.x += r.spinX * dt;
          r.mesh.rotation.y += r.spinY * dt;
          r.mat.opacity = 0.9 * fade;
        }
      },
    });
  }

  /** Venom: Ferocious black-and-crimson 3D symbiote claw slash bursts (plus tendril whip if ranged)! */
  private spawnSymbioteSlash(origin: THREE.Vector3, targetPos: THREE.Vector3, isRanged: boolean, hit: boolean): Promise<void> {
    return new Promise((resolve) => {
      const triggerClawBurst = () => {
        const slashGroup = new THREE.Group();
        slashGroup.position.copy(targetPos);
        slashGroup.lookAt(origin);

        const blackMat = new THREE.MeshBasicMaterial({
          color: '#09090b',
          transparent: true,
          opacity: 0.95,
          side: THREE.DoubleSide,
        });
        const crimsonMat = new THREE.MeshBasicMaterial({
          color: '#dc2626',
          transparent: true,
          opacity: 0.92,
          side: THREE.DoubleSide,
          blending: THREE.AdditiveBlending,
          depthWrite: false,
        });
        const whiteMat = new THREE.MeshBasicMaterial({
          color: '#f8fafc',
          transparent: true,
          opacity: 0.85,
          side: THREE.DoubleSide,
        });

        // 3 parallel curved symbiote claw slashes + cross-rip arc!
        const offsets = [-0.17, 0, 0.17];
        offsets.forEach((off, idx) => {
          const arcGeo = new THREE.TorusGeometry(0.42 + idx * 0.04, 0.042, 6, 18, Math.PI * 0.72);
          const crimsonArc = new THREE.Mesh(arcGeo, crimsonMat);
          crimsonArc.position.set(off, off * 0.45, 0.12);
          crimsonArc.rotation.z = -0.65 + idx * 0.08;

          const blackCore = new THREE.Mesh(new THREE.TorusGeometry(0.40 + idx * 0.04, 0.026, 6, 16, Math.PI * 0.68), blackMat);
          blackCore.position.set(off, off * 0.45, 0.14);
          blackCore.rotation.z = -0.65 + idx * 0.08;
          slashGroup.add(crimsonArc, blackCore);
        });

        // Cross slash accent
        const crossSlash = new THREE.Mesh(new THREE.TorusGeometry(0.46, 0.03, 6, 18, Math.PI * 0.68), whiteMat);
        crossSlash.rotation.z = 2.1;
        crossSlash.position.z = 0.16;
        slashGroup.add(crossSlash);

        this.fxGroup.add(slashGroup);
        this.timedFx.push({
          obj: slashGroup,
          life: 0,
          maxLife: 0.36,
          onUpdate: (t) => {
            const s = 0.45 + Math.sin(Math.min(1, t * 2.2) * (Math.PI / 2)) * 0.95;
            slashGroup.scale.set(s, s, s);
            slashGroup.rotation.z = t * 0.45;
            const fade = t < 0.45 ? 1 : Math.max(0, 1 - (t - 0.45) / 0.55);
            blackMat.opacity = 0.95 * fade;
            crimsonMat.opacity = 0.92 * fade;
            whiteMat.opacity = 0.85 * fade;
          },
        });

        if (hit) {
          this.spawnSparks(targetPos, ['#09090b', '#dc2626', '#991b1b', '#f8fafc'], 24, 4.4, 0.06);
          this.spawnShockwave(new THREE.Vector3(targetPos.x, targetPos.y - 0.72, targetPos.z), '#dc2626', 1.65, 0.42);
        }
      };

      if (!isRanged) {
        triggerClawBurst();
        resolve();
        return;
      }

      // Ranged Symbiote Tendril Lash whipping across the board!
      const whipGroup = new THREE.Group();
      const side = new THREE.Vector3(-(targetPos.z - origin.z), 0, targetPos.x - origin.x).normalize();
      const pts: THREE.Vector3[] = [];
      for (let i = 0; i <= 14; i++) {
        const f = i / 14;
        const p = new THREE.Vector3().lerpVectors(origin, targetPos, f);
        p.addScaledVector(side, Math.sin(f * Math.PI * 3.5) * 0.16 * Math.sin(f * Math.PI));
        p.y += Math.cos(f * Math.PI * 2.5) * 0.09 * Math.sin(f * Math.PI);
        pts.push(p);
      }
      const curve = new THREE.CatmullRomCurve3(pts);
      const tendrilMat = new THREE.MeshBasicMaterial({ color: '#09090b', transparent: true, opacity: 0.96 });
      const veinMat = new THREE.MeshBasicMaterial({ color: '#dc2626', transparent: true, opacity: 0.9 });
      whipGroup.add(
        new THREE.Mesh(new THREE.TubeGeometry(curve, 22, 0.045, 6, false), tendrilMat),
        new THREE.Mesh(new THREE.TubeGeometry(curve, 22, 0.02, 5, false), veinMat),
      );
      this.fxGroup.add(whipGroup);

      let resolved = false;
      this.timedFx.push({
        obj: whipGroup,
        life: 0,
        maxLife: 0.36,
        onUpdate: (t) => {
          if (t >= 0.45 && !resolved) {
            resolved = true;
            triggerClawBurst();
            resolve();
          }
          if (t > 0.5) {
            const fade = Math.max(0, 1 - (t - 0.5) / 0.5);
            tendrilMat.opacity = 0.96 * fade;
            veinMat.opacity = 0.9 * fade;
          }
        },
      });
    });
  }

  private fireProjectile(
    start: THREE.Vector3,
    end: THREE.Vector3,
    colorHex: string,
    coreHex: string,
    duration = 0.28,
    spinRings = false,
  ): Promise<void> {
    return new Promise((resolve) => {
      const group = new THREE.Group();
      const core = new THREE.Mesh(
        new THREE.SphereGeometry(0.11, 12, 10),
        new THREE.MeshBasicMaterial({ color: coreHex }),
      );
      const aura = new THREE.Mesh(
        new THREE.SphereGeometry(0.21, 12, 10),
        new THREE.MeshBasicMaterial({ color: colorHex, transparent: true, opacity: 0.5 }),
      );
      const tail = new THREE.Mesh(
        new THREE.ConeGeometry(0.11, 0.55, 10),
        new THREE.MeshBasicMaterial({ color: colorHex, transparent: true, opacity: 0.55 }),
      );
      tail.rotation.x = -Math.PI / 2;
      tail.position.z = -0.28;
      group.add(core, aura, tail);

      if (spinRings) {
        const ring1 = new THREE.Mesh(
          new THREE.TorusGeometry(0.28, 0.028, 6, 20),
          new THREE.MeshBasicMaterial({ color: colorHex, transparent: true, opacity: 0.85 }),
        );
        const ring2 = new THREE.Mesh(
          new THREE.TorusGeometry(0.22, 0.024, 6, 20),
          new THREE.MeshBasicMaterial({ color: coreHex, transparent: true, opacity: 0.85 }),
        );
        ring2.rotation.x = Math.PI / 2;
        group.add(ring1, ring2);
      }

      group.position.copy(start);
      group.lookAt(end);
      this.fxGroup.add(group);

      this.projectiles.push({
        mesh: group,
        start: start.clone(),
        end: end.clone(),
        progress: 0,
        duration,
        spinSpeed: spinRings ? 16 : 0,
        onArrive: () => {
          this.fxGroup.remove(group);
          disposeObject3D(group);
          resolve();
        },
      });
    });
  }

  // ---------------------------------------------------------------------------
  // Dynamic Wizard's Chess Camera Framing Helper
  // ---------------------------------------------------------------------------

  private focusClashCamera(posA: THREE.Vector3, posB: THREE.Vector3): void {
    if (!this.cinematicCamEnabled) return;
    const mid = new THREE.Vector3().addVectors(posA, posB).multiplyScalar(0.5);
    const diff = new THREE.Vector3().subVectors(posB, posA);
    const dist = Math.max(1.4, diff.length());
    // Perpendicular dramatic side-3/4 angle so both attacker & defender are framed clearly!
    const perp = new THREE.Vector3(-diff.z, 0, diff.x).normalize();
    if (perp.lengthSq() < 0.01) perp.set(1, 0, 0.4).normalize();
    // Prefer framing from the front/south-ish hemisphere so camera doesn't disorient player
    if (perp.z < -0.2) perp.negate();

    const camPos = mid
      .clone()
      .addScaledVector(perp, Math.min(5.2, 2.7 + dist * 0.45))
      .add(new THREE.Vector3(0, 2.25 + dist * 0.16, 1.35));

    const savedPos = this.camOverride ? this.camOverride.savedPos : this.camera.position.clone();
    const savedTarget = this.camOverride ? this.camOverride.savedTarget : this.controls.target.clone();

    this.camOverride = {
      pos: camPos,
      target: mid.clone().add(new THREE.Vector3(0, 0.65, 0)),
      savedPos,
      savedTarget,
      active: true,
      returning: false,
    };
  }

  private releaseClashCamera(): void {
    if (!this.camOverride) return;
    this.camOverride.active = false;
    this.camOverride.returning = true;
  }

  // ---------------------------------------------------------------------------
  // Choreographed Living Miniature Event Playback!
  // ---------------------------------------------------------------------------

  public async playEvents(state: GameState, events: CombatEvent[]): Promise<void> {
    this.currentState = state;
    this.clearLoS();

    for (const evt of events) {
      if (evt.type === 'move') {
        await this.animateMove(state, evt);
      } else if (evt.type === 'attack') {
        await this.animateAttack(state, evt);
      } else if (evt.type === 'quake') {
        await this.animateQuake(state, evt);
      } else if (evt.type === 'poison') {
        await this.animatePoison(state, evt);
      } else if (evt.type === 'perplex' || evt.type === 'outwit') {
        await this.animateSupportPower(state, evt);
      } else if (evt.type === 'push_damage') {
        await this.animatePushDamage(state, evt);
      } else if (evt.type === 'clear_tokens') {
        const rig = this.rigs.get(evt.actorId);
        if (rig) {
          rig.syncActionTokens(0, false);
          sound.playTokenClear();
          this.spawnShockwave(rig.root.position, '#38bdf8', 0.95, 0.35);
          this.emitCallout(rig.root.position.clone().add(new THREE.Vector3(0, 1.25, 0)), 'CLEARED', '#7dd3fc');
        }
        await sleep(160);
      }
    }

    // Sync final action tokens & cleanup clash cam
    for (const fig of state.figures) {
      const rig = this.rigs.get(fig.instanceId);
      if (rig && !fig.ko) {
        rig.syncActionTokens(fig.actionTokens, true);
      }
    }
    this.releaseClashCamera();
  }

  private async animateMove(state: GameState, evt: CombatEvent): Promise<void> {
    const rig = this.rigs.get(evt.actorId);
    if (!rig) return;

    // Authentic Break Away failure animation (stayed engaged!)
    if (evt.breakAwayFailed) {
      sound.playDiceRoll();
      this.emitCallout(
        rig.root.position.clone().add(new THREE.Vector3(0, 1.48, 0)),
        `BREAK AWAY FAILED (${evt.breakAwayRoll})!`,
        '#f87171',
        true,
      );
      await this.tween(240, (t) => {
        rig.figureGroup.position.x = Math.sin(t * Math.PI * 4) * 0.14 * (1 - t);
      });
      rig.figureGroup.position.x = 0;
      return;
    }

    const path = evt.path;
    if (!path || path.length < 2) return;

    if (evt.breakAwayRoll !== undefined) {
      this.emitCallout(
        rig.root.position.clone().add(new THREE.Vector3(0, 1.48, 0)),
        `BREAK AWAY! (${evt.breakAwayRoll})`,
        '#4ade80',
        true,
      );
    }

    const heavy =
      rig.blueprint.id === 'hero_thor' ||
      rig.blueprint.id === 'hero_hulk' ||
      rig.blueprint.id === 'villain_thanos' ||
      rig.blueprint.id === 'villain_doom' ||
      rig.blueprint.id === 'villain_venom';
    const isMagneto = rig.blueprint.id === 'villain_magneto';
    const isSpiderMan = rig.blueprint.id === 'hero_spiderman';

    // Phasing / Teleport shimmer (Magneto electromagnetic vortex phase!)
    if (evt.isTeleport) {
      const dest = path[path.length - 1];
      const destPos = this.gridToWorld(dest, state.tiles[dest.y][dest.x].elevation);
      sound.playTeleport();
      if (isMagneto) {
        this.spawnMagneticVortex(rig.getWorldChestPosition(), 1.2, 0.42);
      } else {
        this.spawnShockwave(rig.root.position, '#c084fc', 1.35, 0.4);
      }
      this.spawnSparks(rig.getWorldChestPosition(), ['#d946ef', '#dc2626', '#cbd5e1'], 14, 2.5, 0.05);
      await this.tween(180, (t) => {
        rig.figureGroup.scale.set(1 - t * 0.75, 1 + t * 0.35, 1 - t * 0.75);
      });
      rig.root.position.copy(destPos);
      rig.root.rotation.y = faceToward(path[0], dest);
      if (isMagneto) {
        this.spawnMagneticVortex(rig.getWorldChestPosition(), 1.35, 0.46);
      } else {
        this.spawnShockwave(destPos, '#e879f9', 1.4, 0.45);
      }
      this.spawnSparks(rig.getWorldChestPosition(), ['#d946ef', '#a855f7', '#e2e8f0'], 16, 2.8, 0.05);
      await this.tween(210, (t) => {
        rig.figureGroup.scale.set(0.25 + t * 0.75, 1.35 - t * 0.35, 0.25 + t * 0.75);
      });
      rig.figureGroup.scale.set(1, 1, 1);
      return;
    }

    // Leap / Climb soaring parabolic superhero arc (Spider-Man shoots a bright white web-swing line!)
    if (evt.isLeap && path.length >= 2) {
      const startCoord = path[0];
      const endCoord = path[path.length - 1];
      const startPos = this.gridToWorld(startCoord, state.tiles[startCoord.y][startCoord.x].elevation);
      const endPos = this.gridToWorld(endCoord, state.tiles[endCoord.y][endCoord.x].elevation);
      rig.root.rotation.y = faceToward(startCoord, endCoord);
      rig.setPose('leap');
      if (isSpiderMan) {
        sound.playEnergyBlast('web_strike');
        this.spawnWebSwingLine(startPos, endPos, 0.42);
        this.spawnShockwave(startPos, '#f8fafc', 1.0, 0.35);
      } else {
        sound.playFootstep(true);
        this.spawnShockwave(startPos, '#dc2626', 1.0, 0.35);
      }

      const peak = Math.max(startPos.y, endPos.y) + 1.25;
      await this.tween(420, (t) => {
        rig.root.position.lerpVectors(startPos, endPos, t);
        rig.root.position.y = THREE.MathUtils.lerp(startPos.y, endPos.y, t) + Math.sin(t * Math.PI) * (peak - Math.min(startPos.y, endPos.y));
      });
      rig.root.position.copy(endPos);
      sound.playFootstep(true);
      this.spawnShockwave(endPos, isSpiderMan ? '#f8fafc' : '#dc2626', 1.15, 0.35);
      rig.setPose('idle');
      return;
    }

    // Winged Flyers (Iron Man, Thor, Magneto, Storm, Silver Surfer, etc.): Sleek Hover-Flight Glide!
    if (rig.isFlyer || evt.isFlight) {
      rig.setPose('fly');
      sound.playFlightWhoosh(isMagneto);
      const trailColors = isMagneto
        ? ['#d946ef', '#dc2626', '#cbd5e1']
        : [rig.blueprint.accentColor, rig.blueprint.secondaryColor, '#ffffff'];
      for (let i = 1; i < path.length; i++) {
        const a = path[i - 1];
        const b = path[i];
        const fromPos = this.gridToWorld(a, state.tiles[a.y][a.x].elevation);
        const toPos = this.gridToWorld(b, state.tiles[b.y][b.x].elevation);
        const targetAngle = faceToward(a, b);
        const startAngle = rig.root.rotation.y;
        const angleDiff = Math.atan2(Math.sin(targetAngle - startAngle), Math.cos(targetAngle - startAngle));
        const flyArc = Math.abs(toPos.y - fromPos.y) > 0.05 ? 0.45 : 0.14;

        this.spawnSparks(rig.root.position.clone().add(new THREE.Vector3(0, 0.35, 0)), trailColors, 5, 1.8, 0.036);
        await this.tween(155, (t) => {
          rig.root.position.lerpVectors(fromPos, toPos, t);
          rig.root.position.y = THREE.MathUtils.lerp(fromPos.y, toPos.y, t) + Math.sin(t * Math.PI) * flyArc;
          rig.root.rotation.y = startAngle + angleDiff * Math.min(1, t * 2.5);
        });
        rig.root.position.copy(toPos);
        rig.root.rotation.y = targetAngle;
      }
      rig.setPose('idle');
      return;
    }

    // Living Miniature Marching Step-by-Step!
    rig.setPose('walk');
    for (let i = 1; i < path.length; i++) {
      const a = path[i - 1];
      const b = path[i];
      const fromPos = this.gridToWorld(a, state.tiles[a.y][a.x].elevation);
      const toPos = this.gridToWorld(b, state.tiles[b.y][b.x].elevation);
      const targetAngle = faceToward(a, b);
      const startAngle = rig.root.rotation.y;
      const angleDiff = Math.atan2(Math.sin(targetAngle - startAngle), Math.cos(targetAngle - startAngle));
      const elevJump = Math.abs(toPos.y - fromPos.y) > 0.05 ? 0.36 : 0.08;

      sound.playFootstep(heavy);
      await this.tween(175, (t) => {
        rig.root.position.lerpVectors(fromPos, toPos, t);
        rig.root.position.y = THREE.MathUtils.lerp(fromPos.y, toPos.y, t) + Math.sin(t * Math.PI) * elevJump;
        rig.root.rotation.y = startAngle + angleDiff * Math.min(1, t * 2.2);
      });
      rig.root.position.copy(toPos);
      rig.root.rotation.y = targetAngle;
    }
    rig.setPose('idle');
  }

  private async animateAttack(state: GameState, evt: CombatEvent): Promise<void> {
    const attackerRig = this.rigs.get(evt.actorId);
    const defenderRig = evt.targetId ? this.rigs.get(evt.targetId) : undefined;
    const attacker = getFigure(state, evt.actorId);
    const defender = evt.targetId ? getFigure(state, evt.targetId) : undefined;
    if (!attackerRig || !defenderRig || !attacker || !defender) return;

    // 1. Frame both miniatures with Wizard's Chess Clash Cam!
    this.focusClashCamera(attackerRig.root.position, defenderRig.root.position);
    sound.playDiceRoll();

    // Face each other dramatically
    const atkPos = attackerRig.root.position.clone();
    const defPos = defenderRig.root.position.clone();
    attackerRig.root.rotation.y = Math.atan2(defPos.x - atkPos.x, defPos.z - atkPos.z);
    defenderRig.root.rotation.y = Math.atan2(atkPos.x - defPos.x, atkPos.z - defPos.z);

    const style = attackerRig.blueprint.attackStyle;

    if (evt.isRanged) {
      // --- CHARACTER-SPECIFIC RANGED SUPERHERO CLASH ---
      attackerRig.setPose('ranged_aim');
      await sleep(250);

      sound.playEnergyBlast(style);
      attackerRig.setPose('ranged_fire');

      const startPt = attackerRig.getWorldEmitterPosition();
      const leftStart = attackerRig.getWorldLeftEmitterPosition();
      const rightStart = attackerRig.getWorldRightEmitterPosition();
      const chestStart = attackerRig.getWorldChestPosition();
      const endPt = defenderRig.getWorldChestPosition();
      if (!evt.hit) {
        // Visually graze wide past the target on a miss!
        endPt.x += (Math.random() > 0.5 ? 1 : -1) * 0.55;
        endPt.y += 0.25;
      }

      if (style === 'web_strike') {
        // Spider-Man: Bright white 3D Web-Line strands shooting across the board!
        await this.spawnWebLines(leftStart, rightStart, endPt, Boolean(evt.hit));
        if (evt.hit) this.shakeIntensity = evt.isCritHit ? 0.22 : 0.12;
      } else if (style === 'repulsor_beam') {
        // Iron Man: Twin crackling electric-cyan Repulsors + gold-white Unibeam!
        await this.spawnRepulsorAndUnibeam(leftStart, rightStart, chestStart, endPt, Boolean(evt.hit));
        if (evt.hit) this.shakeIntensity = evt.isCritHit ? 0.30 : 0.18;
      } else if (style === 'mjolnir_lightning') {
        // Thor: Mjolnir electric throw + overhead jagged blue sky-to-ground Lightning Bolt!
        await this.fireProjectile(startPt, endPt, '#38bdf8', '#e2e8f0', 0.24, true);
        if (evt.hit) {
          sound.playThunderStrike();
          this.shakeIntensity = evt.isCritHit ? 0.36 : 0.24;
          this.spawnSkyLightningStrike(defenderRig.root.position, Boolean(evt.isCritHit));
        } else {
          this.spawnSparks(endPt, ['#38bdf8', '#e2e8f0'], 10, 2.5, 0.045);
        }
      } else if (style === 'mystic_bolt') {
        // Doctor Doom: Crackling emerald-gold mystic lightning arcs + rune sigil!
        await this.spawnDoomMysticArcs(leftStart, rightStart, endPt, Boolean(evt.hit));
        if (evt.hit) this.shakeIntensity = evt.isCritHit ? 0.30 : 0.18;
      } else if (style === 'magnetic_storm') {
        // Magneto: Swirling magenta magnetic vortex rings + metallic shrapnel sparks!
        await this.fireProjectile(startPt, endPt, '#d946ef', '#dc2626', 0.26, true);
        this.spawnMagneticVortex(endPt, evt.hit ? 1.65 : 1.0, 0.56);
        if (evt.hit) {
          this.shakeIntensity = evt.isCritHit ? 0.32 : 0.20;
          this.spawnMetallicShrapnel(endPt, evt.isCritHit ? 24 : 16);
          this.spawnShockwave(defenderRig.root.position, '#d946ef', 1.75, 0.45);
        } else {
          this.spawnSparks(endPt, ['#d946ef', '#cbd5e1'], 10, 2.4, 0.045);
        }
      } else if (style === 'shield_ricochet') {
        // Captain America: Spinning Vibranium Shield throw -> kinetic ring -> bounce back!
        await this.fireProjectile(startPt, endPt, '#ef4444', '#38bdf8', 0.22, true);
        if (evt.hit) {
          this.shakeIntensity = evt.isCritHit ? 0.26 : 0.16;
          this.spawnSparks(endPt, ['#ef4444', '#ffffff', '#38bdf8'], 20, 4.2, 0.05);
          this.spawnShockwave(defenderRig.root.position, '#38bdf8', 1.55, 0.40);
        }
        // Boomerang return back to Captain America!
        void this.fireProjectile(endPt, startPt, '#2563eb', '#ffffff', 0.22, true);
      } else if (style === 'illusion_bolt') {
        // Loki: Emerald-gold Asgardian illusion bolts & arcane ring from Tesseract scepter!
        await this.spawnDoomMysticArcs(leftStart, rightStart, endPt, Boolean(evt.hit));
        this.spawnShockwave(defenderRig.root.position, '#10b981', 1.6, 0.42);
        if (evt.hit) this.shakeIntensity = evt.isCritHit ? 0.28 : 0.16;
      } else if (style === 'pumpkin_bomb') {
        // Green Goblin: Lobbed blazing orange Pumpkin Bomb -> fiery explosion blast!
        await this.fireProjectile(startPt, endPt, '#f97316', '#facc15', 0.28, true);
        this.spawnShockwave(defenderRig.root.position, '#f97316', evt.hit ? 1.95 : 1.1, 0.48);
        this.spawnSparks(endPt, ['#f97316', '#facc15', '#ef4444', '#a855f7'], evt.hit ? 28 : 12, 4.8, 0.06);
        if (evt.hit) this.shakeIntensity = evt.isCritHit ? 0.34 : 0.22;
      } else if (
        style === 'infinity_beam' ||
        style === 'cosmic_surf' ||
        style === 'celestial_judgment' ||
        style === 'power_cosmic' ||
        style === 'planetary_wrath'
      ) {
        // Thanos / Silver Surfer / 300pt Cosmic Entities: Monumental Cosmic Beam & Vortex!
        await this.spawnRepulsorAndUnibeam(leftStart, rightStart, chestStart, endPt, Boolean(evt.hit));
        this.spawnMagneticVortex(endPt, evt.hit ? 2.1 : 1.15, 0.62);
        const cols =
          style === 'cosmic_surf'
            ? ['#e0f2fe', '#38bdf8', '#cbd5e1', '#ffffff']
            : style === 'celestial_judgment'
            ? ['#ef4444', '#facc15', '#fef08a', '#f97316']
            : style === 'power_cosmic'
            ? ['#c026d3', '#a855f7', '#3b82f6', '#e9d5ff']
            : style === 'planetary_wrath'
            ? ['#9333ea', '#f59e0b', '#dc2626', '#fde047']
            : ['#a855f7', '#3b82f6', '#ef4444', '#f97316', '#22c55e', '#facc15'];
        const ringCol =
          style === 'cosmic_surf'
            ? '#38bdf8'
            : style === 'power_cosmic'
            ? '#c026d3'
            : style === 'planetary_wrath'
            ? '#a855f7'
            : '#eab308';
        this.spawnSparks(endPt, cols, evt.hit ? 38 : 14, 5.5, 0.07);
        if (evt.hit) {
          this.shakeIntensity = evt.isCritHit ? 0.48 : 0.32;
          this.spawnShockwave(defenderRig.root.position, ringCol, 2.35, 0.56);
        }
      } else if (style === 'optic_blast' || style === 'solar_beam' || style === 'photon_blast') {
        // Cyclops ruby-quartz visor beam / Vision Mind-Stone solar beam / Captain Marvel photon blast!
        const beamCol = style === 'optic_blast' ? '#ef4444' : '#facc15';
        const coreCol = style === 'optic_blast' ? '#fca5a5' : '#fef9c3';
        await this.fireProjectile(startPt, endPt, beamCol, coreCol, 0.20, false);
        this.spawnShockwave(defenderRig.root.position, beamCol, evt.hit ? 1.85 : 1.0, 0.45);
        this.spawnSparks(endPt, [beamCol, coreCol, '#ffffff'], evt.hit ? 28 : 12, 4.6, 0.055);
        if (evt.hit) this.shakeIntensity = evt.isCritHit ? 0.34 : 0.22;
      } else if (style === 'psychic_wave' || style === 'hex_chaos' || style === 'empath_strike') {
        // Professor X telepathic waves / Scarlet Witch chaos hex / Mantis empath pulse!
        const c1 = style === 'psychic_wave' ? '#38bdf8' : style === 'empath_strike' ? '#4ade80' : '#ec4899';
        const c2 = style === 'psychic_wave' || style === 'empath_strike' ? '#facc15' : '#dc2626';
        await this.fireProjectile(startPt, endPt, c1, c2, 0.25, true);
        this.spawnMagneticVortex(endPt, evt.hit ? 1.65 : 0.95, 0.52);
        this.spawnShockwave(defenderRig.root.position, c1, evt.hit ? 1.8 : 1.0, 0.46);
        this.spawnSparks(endPt, [c1, c2, '#ffffff'], evt.hit ? 24 : 10, 4.2, 0.05);
        if (evt.hit) this.shakeIntensity = evt.isCritHit ? 0.30 : 0.18;
      } else if (style === 'phoenix_fire' || style === 'heavy_cannon' || style === 'quad_blasters' || style === 'war_machine_barrage') {
        // Jean Grey Phoenix Fire / Rocket Heavy Cannon / Star-Lord Quad Blasters / War Machine Gatling & Missiles!
        const c1 = style === 'quad_blasters' ? '#38bdf8' : style === 'war_machine_barrage' ? '#ef4444' : '#f97316';
        const c2 = style === 'phoenix_fire' || style === 'war_machine_barrage' ? '#facc15' : '#ef4444';
        await this.fireProjectile(startPt, endPt, c1, c2, 0.22, true);
        this.spawnShockwave(defenderRig.root.position, c1, evt.hit ? 1.9 : 1.05, 0.46);
        this.spawnSparks(endPt, [c1, c2, '#fef08a', '#ffffff'], evt.hit ? 28 : 12, 4.8, 0.058);
        if (evt.hit) this.shakeIntensity = evt.isCritHit ? 0.34 : 0.20;
      } else if (style === 'lightning_tempest') {
        // Storm: Sky-to-ground Tempest Lightning Strike!
        await this.fireProjectile(startPt, endPt, '#38bdf8', '#fef08a', 0.20, false);
        if (evt.hit) {
          sound.playThunderStrike();
          this.shakeIntensity = evt.isCritHit ? 0.36 : 0.24;
          this.spawnSkyLightningStrike(defenderRig.root.position, Boolean(evt.isCritHit));
        } else {
          this.spawnSparks(endPt, ['#38bdf8', '#fef08a'], 10, 2.6, 0.045);
        }
      } else if (style === 'kinetic_cards' || style === 'trick_arrow' || style === 'spy_shot' || style === 'katana_barrage') {
        // Gambit charged cards / Hawkeye trick arrow / Mystique sidearm / Deadpool guns!
        const c1 =
          style === 'kinetic_cards'
            ? '#ec4899'
            : style === 'trick_arrow'
            ? '#a855f7'
            : style === 'katana_barrage'
            ? '#ef4444'
            : '#38bdf8';
        const c2 = style === 'kinetic_cards' ? '#f472b6' : '#facc15';
        await this.fireProjectile(startPt, endPt, c1, c2, 0.20, style === 'kinetic_cards');
        if (evt.hit) {
          this.shakeIntensity = evt.isCritHit ? 0.28 : 0.16;
          this.spawnShockwave(defenderRig.root.position, c1, 1.55, 0.40);
          this.spawnSparks(endPt, [c1, c2, '#ffffff'], 22, 4.4, 0.05);
        }
      } else if (style === 'tentacle_crush' || style === 'vine_smash') {
        // Doc Ock / Groot reach strike!
        const c1 = style === 'vine_smash' ? '#22c55e' : '#94a3b8';
        const c2 = style === 'vine_smash' ? '#92400e' : '#f97316';
        await this.fireProjectile(startPt, endPt, c1, c2, 0.20, false);
        if (evt.hit) {
          this.shakeIntensity = evt.isCritHit ? 0.32 : 0.22;
          this.spawnShockwave(defenderRig.root.position, c1, 1.75, 0.44);
          this.spawnSparks(endPt, [c1, c2, '#ffffff'], 24, 4.6, 0.055);
        }
      } else {
        // Venom: Ferocious black-and-crimson symbiote tendril lash + claw burst!
        await this.spawnSymbioteSlash(startPt, endPt, true, Boolean(evt.hit));
        if (evt.hit) this.shakeIntensity = evt.isCritHit ? 0.28 : 0.16;
      }
    } else {
      // --- MELEE WIZARD'S CHESS LUNGE & CHARACTER SIGNATURE IMPACT ---
      attackerRig.setPose('melee_windup');
      await sleep(240);

      // Lunge forward across the square edge toward target!
      const lungeTarget = atkPos.clone().lerp(defPos, 0.42);
      lungeTarget.y = Math.max(atkPos.y, defPos.y);
      attackerRig.setPose('melee_strike');
      await this.tween(130, (t) => {
        attackerRig.root.position.lerpVectors(atkPos, lungeTarget, t);
      });

      const heavy =
        style === 'mjolnir_lightning' ||
        style === 'symbiote_slash' ||
        style === 'mystic_bolt' ||
        style === 'gamma_smash' ||
        style === 'infinity_beam' ||
        style === 'adamantium_claws' ||
        style === 'tentacle_crush' ||
        style === 'vine_smash' ||
        style === 'photon_blast' ||
        style === 'vibranium_claws' ||
        style === 'katana_barrage' ||
        style === 'beast_pounce' ||
        style === 'juggernaut_charge' ||
        style === 'clobberin_slam' ||
        style === 'dragonfang_slash' ||
        style === 'sand_hammer' ||
        style === 'celestial_judgment' ||
        style === 'power_cosmic' ||
        style === 'planetary_wrath';
      const impactPt = defenderRig.getWorldChestPosition();

      if (evt.hit) {
        sound.playMeleeImpact(heavy);
        this.shakeIntensity = evt.isCritHit ? 0.36 : heavy ? 0.26 : 0.16;

        if (style === 'mjolnir_lightning' || style === 'lightning_tempest') {
          // Thor / Storm: Overhead sky-to-ground jagged blue Lightning Bolt crashes down!
          sound.playThunderStrike();
          this.spawnSkyLightningStrike(defenderRig.root.position, Boolean(evt.isCritHit));
        } else if (
          style === 'gamma_smash' ||
          style === 'vine_smash' ||
          style === 'juggernaut_charge' ||
          style === 'clobberin_slam' ||
          style === 'sand_hammer'
        ) {
          // Hulk / She-Hulk / Groot / Juggernaut / Thing / Sandman: Colossal Earth-Shatter!
          sound.playThunderStrike();
          this.shakeIntensity = evt.isCritHit ? 0.44 : 0.34;
          const ringA =
            style === 'juggernaut_charge'
              ? '#dc2626'
              : style === 'clobberin_slam'
              ? '#ea580c'
              : style === 'sand_hammer'
              ? '#d97706'
              : '#22c55e';
          const ringB =
            style === 'juggernaut_charge'
              ? '#f59e0b'
              : style === 'clobberin_slam'
              ? '#facc15'
              : style === 'sand_hammer'
              ? '#fde68a'
              : '#a3e635';
          this.spawnShockwave(defenderRig.root.position, ringA, 2.2, 0.52);
          this.spawnShockwave(defenderRig.root.position, ringB, 1.4, 0.38);
          this.spawnSparks(impactPt, [ringA, ringB, '#92400e', '#94a3b8'], 32, 5.4, 0.065);
        } else if (
          style === 'adamantium_claws' ||
          style === 'vibranium_claws' ||
          style === 'katana_barrage' ||
          style === 'bamf_slash' ||
          style === 'beast_pounce' ||
          style === 'dragonfang_slash' ||
          style === 'sonic_blitz'
        ) {
          // Claw / Katana / Dragonfang / Sonic Blitz melee slash burst!
          sound.playEnergyBlast(style);
          await this.spawnSymbioteSlash(attackerRig.getWorldChestPosition(), impactPt, false, true);
          const slashCols =
            style === 'vibranium_claws'
              ? ['#a855f7', '#e2e8f0', '#ffffff', '#c084fc']
              : style === 'bamf_slash'
              ? ['#a855f7', '#ec4899', '#dc2626', '#ffffff']
              : style === 'sonic_blitz'
              ? ['#38bdf8', '#e0f2fe', '#ffffff', '#0284c7']
              : style === 'dragonfang_slash'
              ? ['#60a5fa', '#f8fafc', '#facc15', '#ffffff']
              : style === 'beast_pounce'
              ? ['#3b82f6', '#eab308', '#ffffff']
              : ['#f8fafc', '#cbd5e1', '#facc15', '#ef4444'];
          this.spawnSparks(impactPt, slashCols, 24, 4.8, 0.055);
          this.spawnShockwave(defenderRig.root.position, slashCols[0], 1.55, 0.40);
        } else if (style === 'shield_ricochet') {
          // Captain America: Vibranium Shield Bash + cyan kinetic burst!
          sound.playEnergyBlast('shield_ricochet');
          this.spawnShockwave(defenderRig.root.position, '#38bdf8', 1.65, 0.42);
          this.spawnSparks(impactPt, ['#ef4444', '#ffffff', '#2563eb', '#38bdf8'], 22, 4.4, 0.05);
        } else if (
          style === 'infinity_beam' ||
          style === 'cosmic_surf' ||
          style === 'photon_blast' ||
          style === 'solar_beam' ||
          style === 'celestial_judgment' ||
          style === 'power_cosmic' ||
          style === 'planetary_wrath'
        ) {
          // Cosmic / Binary / Solar / Colossal Entity Haymaker!
          sound.playEnergyBlast(style);
          const cCol =
            style === 'cosmic_surf'
              ? '#38bdf8'
              : style === 'power_cosmic'
              ? '#c026d3'
              : style === 'planetary_wrath'
              ? '#9333ea'
              : '#eab308';
          this.spawnShockwave(defenderRig.root.position, cCol, 2.25, 0.52);
          this.spawnSparks(impactPt, ['#a855f7', '#38bdf8', '#facc15', '#ffffff'], 34, 5.4, 0.065);
        } else if (style === 'tentacle_crush') {
          sound.playEnergyBlast('tentacle_crush');
          this.spawnMetallicShrapnel(impactPt, 18);
          this.spawnShockwave(defenderRig.root.position, '#22c55e', 1.85, 0.44);
        } else if (style === 'pumpkin_bomb' || style === 'phoenix_fire') {
          sound.playEnergyBlast(style);
          this.spawnShockwave(defenderRig.root.position, '#f97316', 1.75, 0.44);
          this.spawnSparks(impactPt, ['#f97316', '#facc15', '#ef4444'], 24, 4.6, 0.055);
        } else if (style === 'illusion_bolt' || style === 'hex_chaos' || style === 'psychic_wave') {
          sound.playEnergyBlast(style);
          const col = style === 'hex_chaos' ? '#ec4899' : style === 'psychic_wave' ? '#38bdf8' : '#10b981';
          this.spawnShockwave(defenderRig.root.position, col, 1.6, 0.42);
          this.spawnSparks(impactPt, [col, '#facc15', '#ffffff'], 22, 4.4, 0.05);
        } else if (style === 'symbiote_slash') {
          // Venom: Ferocious black-and-crimson symbiote claw slash burst!
          sound.playEnergyBlast('symbiote_slash');
          await this.spawnSymbioteSlash(attackerRig.getWorldChestPosition(), impactPt, false, true);
        } else if (style === 'web_strike') {
          // Spider-Man: Rapid close-range web-line snap + acrobatic strike!
          sound.playEnergyBlast('web_strike');
          void this.spawnWebLines(
            attackerRig.getWorldLeftEmitterPosition(),
            attackerRig.getWorldRightEmitterPosition(),
            impactPt,
            true,
          );
        } else if (style === 'repulsor_beam') {
          // Iron Man: Point-blank cyan-gold repulsor slam!
          this.spawnSparks(impactPt, ['#22d3ee', '#facc15', '#ffffff'], 22, 4.4);
          this.spawnShockwave(defenderRig.root.position, '#22d3ee', 1.6, 0.42);
        } else if (style === 'mystic_bolt') {
          // Doctor Doom: Electrified emerald-gold gauntlet arc!
          this.spawnLightningBolt(attackerRig.getWorldRightEmitterPosition(), impactPt, '#22c55e', '#facc15', {
            segments: 7,
            jitter: 0.22,
            radius: 0.04,
            forks: 2,
            duration: 0.34,
          });
          this.spawnSparks(impactPt, ['#22c55e', '#facc15', '#ffffff'], 20, 4.2);
          this.spawnShockwave(defenderRig.root.position, '#22c55e', 1.55, 0.42);
        } else if (style === 'magnetic_storm') {
          // Magneto: Magnetic crush vortex + metallic shrapnel!
          this.spawnMagneticVortex(impactPt, 1.4, 0.48);
          this.spawnMetallicShrapnel(impactPt, 14);
          this.spawnShockwave(defenderRig.root.position, '#d946ef', 1.5, 0.42);
        }
      } else {
        sound.playFootstep(false);
      }

      // Hold brief dramatic impact pause, then pull back to square!
      await sleep(95);
      await this.tween(180, (t) => {
        attackerRig.root.position.lerpVectors(lungeTarget, atkPos, t);
      });
      attackerRig.root.position.copy(atkPos);
    }

    // 2. Outcome Callouts & Defender Reaction! (Supports single AND multi-target ranged volleys!)
    const multiHits = evt.multiTargetHits && evt.multiTargetHits.length > 1 ? evt.multiTargetHits : null;

    if (evt.isCritMiss) {
      this.emitCallout(attackerRig.root.position.clone().add(new THREE.Vector3(0, 1.45, 0)), 'CRIT MISS! -1', '#f87171', true);
      await this.animateDialClicks(attackerRig, attacker.clickIndex - 1, attacker.clickIndex, attacker.ko);
      if (attacker.ko) await this.animateKO(state, attackerRig);
      attackerRig.setPose('idle');
      return;
    }

    if (multiHits) {
      // Fire bonus projectile volley to secondary target(s)!
      for (let i = 1; i < multiHits.length; i++) {
        const mh = multiHits[i];
        const secRig = this.rigs.get(mh.targetId);
        if (!secRig) continue;
        const startPt = attackerRig.getWorldEmitterPosition();
        const endPt = secRig.getWorldChestPosition();
        if (!mh.hit) {
          endPt.x += 0.48;
          endPt.y += 0.22;
        }
        await this.fireProjectile(
          startPt,
          endPt,
          attackerRig.blueprint.accentColor,
          attackerRig.blueprint.secondaryColor,
          0.22,
          true,
        );
      }

      for (const mh of multiHits) {
        const tRig = this.rigs.get(mh.targetId);
        const tFig = getFigure(state, mh.targetId);
        if (!tRig || !tFig) continue;
        const cPos = tRig.root.position.clone().add(new THREE.Vector3(0, 1.42, 0));

        if (mh.evadedBy) {
          sound.playPowerCue(false);
          this.emitCallout(cPos, 'SUPER SENSES! EVADED', '#38bdf8', true);
          continue;
        }
        if (!mh.hit) {
          this.emitCallout(cPos, `MISS (${mh.attackTotal} vs ${mh.defenseTotal})`, '#94a3b8');
          continue;
        }

        tRig.setPose('hit_flinch');
        if (evt.useEnergyExplosion) {
          this.spawnShockwave(tRig.root.position, '#f97316', 1.65, 0.4);
          this.spawnSparks(tRig.getWorldChestPosition(), ['#f97316', '#fde047', '#ffffff'], 16, 3.6);
        }
        if (mh.imperviousRoll !== undefined && mh.imperviousRoll >= 5) {
          this.emitCallout(cPos, `IMPERVIOUS! (${mh.imperviousRoll}) — 0 DMG`, '#c084fc', true);
        } else {
          this.emitCallout(
            cPos,
            mh.clicksDealt > 0 ? `-${mh.clicksDealt} CLICK${mh.clicksDealt === 1 ? '' : 'S'}` : 'BLOCKED (0 DMG)',
            mh.clicksDealt > 0 ? '#fb7185' : '#cbd5e1',
            mh.clicksDealt >= 3,
          );
        }

        if (mh.knockbackTo) {
          const kbElev = state.tiles[mh.knockbackTo.y][mh.knockbackTo.x].elevation;
          const kbWorld = this.gridToWorld(mh.knockbackTo, kbElev);
          const startKb = tRig.root.position.clone();
          await this.tween(220, (t) => {
            const ease = 1 - Math.pow(1 - t, 3);
            tRig.root.position.lerpVectors(startKb, kbWorld, ease);
            tRig.root.position.y = THREE.MathUtils.lerp(startKb.y, kbWorld.y, ease) + Math.sin(t * Math.PI) * 0.22;
          });
          tRig.root.position.copy(kbWorld);
          if (mh.knockbackWallSlam) {
            sound.playMeleeImpact(true);
            this.emitCallout(kbWorld.clone().add(new THREE.Vector3(0, 1.5, 0)), 'WALL SLAM! +1', '#fb923c', true);
          } else if (mh.knockbackFall) {
            this.emitCallout(kbWorld.clone().add(new THREE.Vector3(0, 1.5, 0)), 'ROOFTOP FALL! +1', '#fb923c', true);
          }
        }

        if (mh.clicksDealt > 0) {
          await this.animateDialClicks(tRig, Math.max(0, tFig.clickIndex - mh.clicksDealt), tFig.clickIndex, tFig.ko);
        }
        if (tFig.ko) await this.animateKO(state, tRig);
        else tRig.setPose('idle');
      }

      if (evt.splashHits && evt.splashHits.length > 0) {
        for (const sh of evt.splashHits) {
          const sRig = this.rigs.get(sh.targetId);
          const sFig = getFigure(state, sh.targetId);
          if (!sRig || !sFig) continue;
          this.spawnShockwave(sRig.root.position, '#f97316', 1.3, 0.35);
          this.spawnSparks(sRig.getWorldChestPosition(), ['#f97316', '#fde047'], 12, 3.0);
          this.emitCallout(sRig.root.position.clone().add(new THREE.Vector3(0, 1.35, 0)), `SPLASH -${sh.damage}`, '#fb923c');
          if (sh.damage > 0) {
            await this.animateDialClicks(sRig, Math.max(0, sFig.clickIndex - sh.damage), sFig.clickIndex, sFig.ko);
          }
          if (sFig.ko) await this.animateKO(state, sRig);
        }
      }

      attackerRig.setPose('idle');
      await sleep(180);
      return;
    }

    const calloutPos = defenderRig.root.position.clone().add(new THREE.Vector3(0, 1.42, 0));

    if (evt.evadedBy) {
      sound.playPowerCue(false);
      this.emitCallout(calloutPos, 'SUPER SENSES! EVADED', '#38bdf8', true);
      await this.tween(220, (t) => {
        defenderRig.figureGroup.position.x = Math.sin(t * Math.PI) * 0.28;
      });
      defenderRig.figureGroup.position.x = 0;
      attackerRig.setPose('idle');
      return;
    }

    if (!evt.hit) {
      this.emitCallout(calloutPos, `MISS (${evt.attackTotal} vs ${evt.defenseTotal})`, '#94a3b8');
      attackerRig.setPose('idle');
      await sleep(240);
      return;
    }

    // --- HIT CONFIRMED ---
    defenderRig.setPose('hit_flinch');

    if (evt.isCritHit) {
      this.emitCallout(calloutPos.clone().add(new THREE.Vector3(0, 0.35, 0)), 'CRITICAL HIT! 12', '#facc15', true);
    }
    if (evt.bladesRoll !== undefined) {
      this.emitCallout(calloutPos.clone().add(new THREE.Vector3(0.35, 0.18, 0)), `BLADES: ${evt.bladesRoll}`, '#38bdf8');
    }
    if (evt.imperviousRoll !== undefined && evt.imperviousRoll >= 5) {
      this.emitCallout(calloutPos, `IMPERVIOUS! (${evt.imperviousRoll}) — 0 DMG`, '#c084fc', true);
    } else {
      const clicks = evt.clicksDealt ?? 0;
      this.emitCallout(
        calloutPos,
        clicks > 0 ? `-${clicks} CLICK${clicks === 1 ? '' : 'S'}` : 'BLOCKED (0 DMG)',
        clicks > 0 ? '#fb7185' : '#cbd5e1',
        clicks >= 3,
      );
    }

    // Physical Knockback Slide across board!
    if (evt.knockbackTo) {
      const kbElev = state.tiles[evt.knockbackTo.y][evt.knockbackTo.x].elevation;
      const kbWorld = this.gridToWorld(evt.knockbackTo, kbElev);
      const startKb = defenderRig.root.position.clone();
      await this.tween(240, (t) => {
        const ease = 1 - Math.pow(1 - t, 3);
        defenderRig.root.position.lerpVectors(startKb, kbWorld, ease);
        defenderRig.root.position.y = THREE.MathUtils.lerp(startKb.y, kbWorld.y, ease) + Math.sin(t * Math.PI) * 0.25;
      });
      defenderRig.root.position.copy(kbWorld);
      if (evt.knockbackWallSlam) {
        sound.playMeleeImpact(true);
        this.shakeIntensity = 0.28;
        this.spawnSparks(defenderRig.getWorldChestPosition(), ['#fbbf24', '#94a3b8', '#ef4444'], 18, 3.8);
        this.emitCallout(kbWorld.clone().add(new THREE.Vector3(0, 1.5, 0)), 'WALL SLAM! +1', '#fb923c', true);
      } else if (evt.knockbackFall) {
        sound.playMeleeImpact(false);
        this.emitCallout(kbWorld.clone().add(new THREE.Vector3(0, 1.5, 0)), 'ROOFTOP FALL! +1', '#fb923c', true);
      }
    }

    // Step-by-step physical Hero-Tabletop Dial Clicks (*CLACK!* ... *CLACK!*)
    const clicksDealt = evt.clicksDealt ?? 0;
    if (clicksDealt > 0) {
      const startClick = Math.max(0, defender.clickIndex - clicksDealt);
      await this.animateDialClicks(defenderRig, startClick, defender.clickIndex, defender.ko);
    }

    // Energy Explosion splash bolts to adjacent enemies
    if (evt.splashHits && evt.splashHits.length > 0) {
      for (const sh of evt.splashHits) {
        const sRig = this.rigs.get(sh.targetId);
        const sFig = getFigure(state, sh.targetId);
        if (!sRig || !sFig) continue;
        this.spawnShockwave(sRig.root.position, '#f97316', 1.3, 0.35);
        this.spawnSparks(sRig.getWorldChestPosition(), ['#f97316', '#fde047'], 12, 3.0);
        this.emitCallout(sRig.root.position.clone().add(new THREE.Vector3(0, 1.35, 0)), `SPLASH -${sh.damage}`, '#fb923c');
        if (sh.damage > 0) {
          await this.animateDialClicks(sRig, Math.max(0, sFig.clickIndex - sh.damage), sFig.clickIndex, sFig.ko);
        }
        if (sFig.ko) await this.animateKO(state, sRig);
      }
    }

    if (defender.ko) {
      await this.animateKO(state, defenderRig);
    } else {
      defenderRig.setPose('idle');
    }
    attackerRig.setPose('idle');
    await sleep(180);
  }

  private async animateQuake(state: GameState, evt: CombatEvent): Promise<void> {
    const rig = this.rigs.get(evt.actorId);
    if (!rig) return;
    this.focusClashCamera(rig.root.position, rig.root.position.clone().add(new THREE.Vector3(0.8, 0, 0.8)));

    rig.setPose('melee_windup');
    await sleep(240);
    rig.setPose('quake_slam');
    sound.playMeleeImpact(true);
    this.shakeIntensity = 0.38;
    if (rig.blueprint.attackStyle === 'mjolnir_lightning') {
      sound.playThunderStrike();
      this.spawnSkyLightningStrike(rig.root.position, true);
      this.spawnShockwave(rig.root.position, '#38bdf8', 3.4, 0.55);
      this.emitCallout(rig.root.position.clone().add(new THREE.Vector3(0, 1.5, 0)), 'THUNDER QUAKE!', '#38bdf8', true);
    } else {
      this.spawnShockwave(rig.root.position, '#f59e0b', 3.4, 0.55);
      this.spawnSparks(rig.root.position.clone().add(new THREE.Vector3(0, 0.3, 0)), ['#f59e0b', '#94a3b8', '#ffffff'], 26, 4.5);
      this.emitCallout(rig.root.position.clone().add(new THREE.Vector3(0, 1.5, 0)), 'QUAKE!', '#facc15', true);
    }

    if (evt.isCritMiss) {
      const actor = getFigure(state, evt.actorId);
      this.emitCallout(rig.root.position.clone().add(new THREE.Vector3(0, 1.45, 0)), 'CRIT MISS! -1', '#f87171', true);
      if (actor) {
        await this.animateDialClicks(rig, Math.max(0, actor.clickIndex - 1), actor.clickIndex, actor.ko);
        if (actor.ko) await this.animateKO(state, rig);
      }
      rig.setPose('idle');
      return;
    }

    await sleep(220);
    for (const sh of evt.splashHits ?? []) {
      const tRig = this.rigs.get(sh.targetId);
      const tFig = getFigure(state, sh.targetId);
      if (!tRig || !tFig) continue;
      tRig.setPose('hit_flinch');
      const kbWorld = this.gridToWorld(tFig.pos, state.tiles[tFig.pos.y][tFig.pos.x].elevation);
      const startPos = tRig.root.position.clone();
      await this.tween(220, (t) => {
        tRig.root.position.lerpVectors(startPos, kbWorld, t);
      });
      if (sh.damage > 0) {
        this.emitCallout(tRig.root.position.clone().add(new THREE.Vector3(0, 1.35, 0)), `-${sh.damage} CLICKS`, '#fb7185');
        await this.animateDialClicks(tRig, Math.max(0, tFig.clickIndex - sh.damage), tFig.clickIndex, tFig.ko);
      }
      if (tFig.ko) await this.animateKO(state, tRig);
      else tRig.setPose('idle');
    }
    rig.setPose('idle');
  }

  private async animatePoison(state: GameState, evt: CombatEvent): Promise<void> {
    const rig = this.rigs.get(evt.actorId);
    if (!rig) return;
    const isVenom = rig.blueprint.attackStyle === 'symbiote_slash';
    sound.playPowerCue(true);
    this.spawnShockwave(rig.root.position, isVenom ? '#dc2626' : '#84cc16', 2.4, 0.5);
    if (isVenom) {
      this.spawnSparks(rig.getWorldChestPosition(), ['#09090b', '#dc2626', '#84cc16'], 18, 3.6, 0.055);
    }
    this.emitCallout(
      rig.root.position.clone().add(new THREE.Vector3(0, 1.4, 0)),
      isVenom ? 'SYMBIOTE POISON!' : 'POISON!',
      isVenom ? '#f87171' : '#a3e635',
      true,
    );
    await sleep(220);

    for (const sh of evt.splashHits ?? []) {
      const tRig = this.rigs.get(sh.targetId);
      const tFig = getFigure(state, sh.targetId);
      if (!tRig || !tFig) continue;
      this.spawnSparks(
        tRig.getWorldChestPosition(),
        isVenom ? ['#09090b', '#dc2626', '#84cc16'] : ['#84cc16', '#bef264'],
        12,
        2.6,
        0.045,
      );
      await this.animateDialClicks(tRig, Math.max(0, tFig.clickIndex - sh.damage), tFig.clickIndex, tFig.ko);
      if (tFig.ko) await this.animateKO(state, tRig);
    }
  }

  private async animateSupportPower(state: GameState, evt: CombatEvent): Promise<void> {
    const aRig = this.rigs.get(evt.actorId);
    const tRig = evt.targetId ? this.rigs.get(evt.targetId) : undefined;
    if (!aRig || !tRig) return;
    const isOutwit = evt.type === 'outwit';
    sound.playPowerCue(isOutwit);
    const color = isOutwit ? '#f43f5e' : '#a3e635';
    this.spawnShockwave(tRig.root.position, color, 1.45, 0.45);
    this.spawnSparks(tRig.getWorldChestPosition(), [color, '#ffffff'], 14, 2.6, 0.045);
    const label = isOutwit
      ? evt.outwittedPowerId
        ? `OUTWITTED ${evt.outwittedPowerId.replace(/_/g, ' ').toUpperCase()}!`
        : 'OUTWITTED!'
      : 'PERPLEXED!';
    this.emitCallout(
      tRig.root.position.clone().add(new THREE.Vector3(0, 1.45, 0)),
      label,
      color,
      true,
    );
    await sleep(340);
  }

  private async animatePushDamage(state: GameState, evt: CombatEvent): Promise<void> {
    const rig = this.rigs.get(evt.actorId);
    const fig = getFigure(state, evt.actorId);
    if (!rig || !fig) return;
    rig.syncActionTokens(fig.actionTokens, true);
    await sleep(160);
    if (evt.indomitableProtected || (evt.clicksDealt ?? 0) <= 0) {
      sound.playPowerCue(false);
      this.spawnShockwave(rig.root.position, '#60a5fa', 1.35, 0.42);
      this.emitCallout(rig.root.position.clone().add(new THREE.Vector3(0, 1.45, 0)), 'INDOMITABLE! (0 DMG)', '#60a5fa', true);
      await sleep(240);
      return;
    }
    this.emitCallout(rig.root.position.clone().add(new THREE.Vector3(0, 1.42, 0)), 'PUSHING! -1 CLICK', '#fb923c', true);
    await this.animateDialClicks(rig, Math.max(0, fig.clickIndex - 1), fig.clickIndex, fig.ko);
    if (fig.ko) {
      await this.animateKO(state, rig);
    }
  }

  /** Step-by-step physical Hero-Tabletop dial twist with authentic *CLACK!* rhythm! */
  private async animateDialClicks(rig: MiniatureRig, fromIdx: number, toIdx: number, finalKo: boolean): Promise<void> {
    const steps = Math.max(1, toIdx - fromIdx);
    for (let i = 1; i <= steps; i++) {
      const idx = fromIdx + i;
      const isKoStep = finalKo && i === steps;
      rig.triggerDialClick(idx, isKoStep);
      await sleep(175);
    }
  }

  /** Sorcerer's Stone Wizard's Chess Shatter & Topple KO! */
  private async animateKO(state: GameState, rig: MiniatureRig): Promise<void> {
    if (!rig.root.visible) return;
    sound.playShatterKO();
    this.shakeIntensity = 0.42;
    const pos = rig.root.position.clone();
    this.emitCallout(pos.clone().add(new THREE.Vector3(0, 1.6, 0)), 'K.O.!', '#ef4444', true);
    this.spawnShockwave(pos, '#ef4444', 2.1, 0.55);
    this.spawnShatterDebris(pos.clone().add(new THREE.Vector3(0, 0.45, 0)), rig.getPaletteColors(), pos.y);
    rig.setPose('ko_fallen');
    await sleep(760);

    // Smoothly sink/fade the fallen figurine off the board so the tile stays tactically playable
    const startY = rig.root.position.y;
    await this.tween(360, (t) => {
      rig.root.position.y = startY - t * 0.45;
      rig.root.scale.setScalar(Math.max(0.01, 1 - t));
    });
    rig.root.visible = false;
    rig.root.scale.setScalar(1);
    rig.setPose('idle');
    void state;
  }

  private tween(durationMs: number, onStep: (t: number) => void): Promise<void> {
    return new Promise((resolve) => {
      const start = performance.now();
      const tick = (now: number) => {
        const t = Math.min(1, (now - start) / durationMs);
        onStep(t);
        if (t < 1) requestAnimationFrame(tick);
        else resolve();
      };
      requestAnimationFrame(tick);
    });
  }

  // ---------------------------------------------------------------------------
  // Pointer Picking & Main Render Loop
  // ---------------------------------------------------------------------------

  private updatePointer(ev: PointerEvent): void {
    const rect = this.renderer.domElement.getBoundingClientRect();
    this.pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1;
    this.pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1;
  }

  private static intersectRayAABB(
    ox: number, oy: number, oz: number,
    dx: number, dy: number, dz: number,
    minX: number, minY: number, minZ: number,
    maxX: number, maxY: number, maxZ: number,
  ): number | null {
    let tMin = 0.05;
    let tMax = Infinity;
    const checks: Array<[number, number, number, number]> = [
      [ox, dx, minX, maxX],
      [oy, dy, minY, maxY],
      [oz, dz, minZ, maxZ],
    ];
    for (let i = 0; i < 3; i++) {
      const [o, d, mn, mx] = checks[i];
      if (Math.abs(d) < 1e-8) {
        if (o < mn || o > mx) return null;
      } else {
        const inv = 1 / d;
        let t1 = (mn - o) * inv;
        let t2 = (mx - o) * inv;
        if (t1 > t2) {
          const tmp = t1;
          t1 = t2;
          t2 = tmp;
        }
        if (t1 > tMin) tMin = t1;
        if (t2 < tMax) tMax = t2;
        if (tMin > tMax) return null;
      }
    }
    return tMin;
  }

  private static intersectRayCylinder(
    ox: number, oy: number, oz: number,
    dx: number, dy: number, dz: number,
    cx: number, cz: number, yMin: number, yMax: number, rad: number,
  ): number | null {
    let tYMin = -Infinity;
    let tYMax = Infinity;
    if (Math.abs(dy) > 1e-6) {
      let t1 = (yMin - oy) / dy;
      let t2 = (yMax - oy) / dy;
      if (t1 > t2) {
        const tmp = t1;
        t1 = t2;
        t2 = tmp;
      }
      tYMin = t1;
      tYMax = t2;
    } else if (oy < yMin || oy > yMax) {
      return null;
    }
    const rx = ox - cx;
    const rz = oz - cz;
    const a = dx * dx + dz * dz;
    const b = 2 * (rx * dx + rz * dz);
    const c = rx * rx + rz * rz - rad * rad;
    let tCMin = -Infinity;
    let tCMax = Infinity;
    if (a > 1e-8) {
      const disc = b * b - 4 * a * c;
      if (disc < 0) return null;
      const sq = Math.sqrt(disc);
      tCMin = (-b - sq) / (2 * a);
      tCMax = (-b + sq) / (2 * a);
    } else if (c > 0) {
      return null;
    }
    const tEnter = Math.max(tYMin, tCMin, 0.05);
    const tExit = Math.min(tYMax, tCMax);
    return tEnter <= tExit ? tEnter : null;
  }

  private pickUnderPointer(): { coord: GridCoord | null; figureId: string | null } {
    if (!this.currentState) return { coord: null, figureId: null };
    this.raycaster.setFromCamera(this.pointer, this.camera);
    const { origin, direction } = this.raycaster.ray;
    const ox = origin.x, oy = origin.y, oz = origin.z;
    const dx = direction.x, dy = direction.y, dz = direction.z;

    // 1. O(1) analytical tile pick: nearest hit across elevated 3D rooftop AABBs & ground plane y=0.01!
    let bestTileT = Infinity;
    let hitCoord: GridCoord | null = null;
    const halfW = (this.boardWidth - 1) * 0.5;
    const halfH = (this.boardHeight - 1) * 0.5;

    if (Math.abs(dy) > 1e-6) {
      const tPlane = (0.01 - oy) / dy;
      if (tPlane > 0.05) {
        const gx = Math.round(ox + dx * tPlane + halfW);
        const gy = Math.round(oz + dz * tPlane + halfH);
        if (gx >= 0 && gx < this.boardWidth && gy >= 0 && gy < this.boardHeight) {
          const tile = this.currentState.tiles[gy]?.[gx];
          if (tile && !(tile.elevation > 0 && tile.terrain !== 'blocking')) {
            bestTileT = tPlane;
            hitCoord = { x: gx, y: gy };
          }
        }
      }
    }

    for (let gy = 0; gy < this.boardHeight; gy++) {
      const row = this.currentState.tiles[gy];
      const wz = gy - halfH;
      for (let gx = 0; gx < this.boardWidth; gx++) {
        if (!(row[gx].elevation > 0 && row[gx].terrain !== 'blocking')) continue;
        const elevH = this.getElevationY(row[gx].elevation) + 0.02;
        const wx = gx - halfW;
        const tHit = TabletopScene.intersectRayAABB(
          ox, oy, oz, dx, dy, dz,
          wx - 0.49, 0.0, wz - 0.49,
          wx + 0.49, elevH, wz + 0.49,
        );
        if (tHit !== null && tHit < bestTileT) {
          bestTileT = tHit;
          hitCoord = { x: gx, y: gy };
        }
      }
    }

    // During movement selection, prioritize glowing reachable destination tiles even behind tall miniatures!
    if (hitCoord && this.highlightedTileKeys.has(`${hitCoord.x},${hitCoord.y}`)) {
      return { coord: hitCoord, figureId: null };
    }

    // 2. O(N_figs) analytical Ray-Cylinder picking against living miniatures (zero triangle raycasting!)
    let bestFigT = Infinity;
    let bestFigId: string | null = null;
    for (const [figId, rig] of this.rigs.entries()) {
      if (!rig.root.visible) continue;
      const p = rig.root.position;
      const tHit = TabletopScene.intersectRayCylinder(
        ox, oy, oz, dx, dy, dz,
        p.x, p.z, p.y, p.y + rig.pickHeight, 0.44,
      );
      if (tHit !== null && tHit < bestFigT) {
        bestFigT = tHit;
        bestFigId = figId;
      }
    }
    if (bestFigId) {
      const fig = getFigure(this.currentState, bestFigId);
      return { coord: fig ? fig.pos : null, figureId: bestFigId };
    }

    if (hitCoord) {
      const fig = this.currentState.figures.find((f) => !f.ko && f.pos.x === hitCoord!.x && f.pos.y === hitCoord!.y);
      return { coord: hitCoord, figureId: fig ? fig.instanceId : null };
    }

    return { coord: null, figureId: null };
  }

  private bindEvents(): void {
    const dom = this.renderer.domElement;

    // Prevent Windows browser auto-scroll & stray context menu when middle/right-dragging to pan
    dom.addEventListener('mousedown', (e) => {
      if (e.button === 1) e.preventDefault();
    });
    dom.addEventListener('auxclick', (e) => {
      if (e.button === 1) e.preventDefault();
    });

    dom.addEventListener('pointerdown', (e) => {
      this.activeDomPointers.add(e.pointerId);
      if (this.activeDomPointers.size >= 2) {
        this.hadMultiTouchGesture = true;
      } else {
        this.hadMultiTouchGesture = false;
        this.pointerDownPos = { x: e.clientX, y: e.clientY };
      }
    });

    dom.addEventListener('pointermove', (e) => {
      if (this.activeDomPointers.size >= 2) return;
      this.updatePointer(e);
      const { coord, figureId } = this.pickUnderPointer();
      if (coord) {
        const pos = this.gridToWorld(coord, this.getTileElevation(coord));
        this.hoverTileMesh.position.set(pos.x, pos.y + 0.025, pos.z);
        this.hoverTileMesh.visible = true;
      } else {
        this.hoverTileMesh.visible = false;
      }
      this.onHoverTile?.(coord, figureId);
    });

    dom.addEventListener('pointerup', (e) => {
      this.activeDomPointers.delete(e.pointerId);
      const wasMulti = this.hadMultiTouchGesture;
      if (this.activeDomPointers.size === 0) this.hadMultiTouchGesture = false;
      if (wasMulti || e.button !== 0) return;
      const dist = Math.hypot(e.clientX - this.pointerDownPos.x, e.clientY - this.pointerDownPos.y);
      if (dist > 6) return; // Was an orbit/pan drag, not a click!

      this.updatePointer(e);
      const { coord, figureId } = this.pickUnderPointer();
      if (figureId) {
        this.onFigureClick?.(figureId);
      } else if (coord) {
        this.onTileClick?.(coord);
      }
    });

    dom.addEventListener('pointercancel', (e) => {
      this.activeDomPointers.delete(e.pointerId);
      if (this.activeDomPointers.size === 0) this.hadMultiTouchGesture = false;
    });

    window.addEventListener('resize', this.handleResize);
    if (typeof ResizeObserver !== 'undefined') {
      this.resizeObserver = new ResizeObserver(() => this.handleResize());
      this.resizeObserver.observe(this.container);
    }
    window.addEventListener('keydown', (e) => {
      if (e.key === 'r' || e.key === 'R') this.resetCamera();
    });
  }

  private handleResize = (): void => {
    const w = this.container.clientWidth;
    const h = this.container.clientHeight;
    if (w <= 0 || h <= 0) return;
    this.camera.aspect = w / h;
    if (this.showcaseBpId) {
      this.applyShowcaseCamera();
    } else if (this.arenaPreviewPane) {
      this.applyArenaPreviewCamera();
    } else {
      this.camera.clearViewOffset();
      this.camera.updateProjectionMatrix();
    }
    this.renderer.setSize(w, h);
  };

  private startLoop(): void {
    const loop = () => {
      this.animFrameId = requestAnimationFrame(loop);
      const dt = Math.min(0.05, this.clock.getDelta());
      const elapsed = this.clock.elapsedTime;

      // Update showcase turntable miniature OR framed Arena preview (auto-orbits when enabled, always supports free 3D drag!)
      if (this.showcaseBpId && this.showcaseRig) {
        if (this.showcaseAutoRotate) {
          this.showcaseYaw += dt * 0.62;
          this.applyShowcaseCamera();
        }
        this.showcaseRig.update(dt, elapsed);
      } else if (this.arenaPreviewPane && this.showcaseAutoRotate) {
        this.arenaPreviewYaw += dt * 0.22;
        this.applyArenaPreviewCamera();
      }

      // Update cozy library candle flicker & drifting dust motes when visible
      if (this.libraryScenery.root.visible) {
        this.libraryScenery.update(elapsed);
      }

      // Update all articulated miniatures (and detect active motion for on-demand shadow refresh!)
      let hasActiveMotion = false;
      for (const rig of this.rigs.values()) {
        if (rig.root.visible) {
          rig.update(dt, elapsed);
          if (rig.currentPose !== 'idle') hasActiveMotion = true;
        }
      }

      // Update physics particles & shattering resin debris
      for (let i = this.particles.length - 1; i >= 0; i--) {
        const p = this.particles[i];
        p.life += dt;
        if (p.life >= p.maxLife) {
          this.fxGroup.remove(p.mesh);
          this.particles.splice(i, 1);
          continue;
        }
        p.vel.y -= p.gravity * dt;
        p.mesh.position.addScaledVector(p.vel, dt);
        if (p.mesh.position.y < p.bounceFloor) {
          p.mesh.position.y = p.bounceFloor;
          p.vel.y *= -0.42;
          p.vel.x *= 0.72;
          p.vel.z *= 0.72;
          p.rotVel.multiplyScalar(0.65);
        }
        p.mesh.rotation.x += p.rotVel.x * dt;
        p.mesh.rotation.y += p.rotVel.y * dt;
        p.mesh.rotation.z += p.rotVel.z * dt;
        if (p.scaleDecay && p.life > p.maxLife * 0.6) {
          const remain = 1 - (p.life - p.maxLife * 0.6) / (p.maxLife * 0.4);
          p.mesh.scale.setScalar(Math.max(0.01, remain));
        }
      }

      // Update expanding shockwave rings
      for (let i = this.rings.length - 1; i >= 0; i--) {
        const r = this.rings[i];
        r.life += dt;
        if (r.life >= r.maxLife) {
          this.fxGroup.remove(r.mesh);
          (r.mesh.material as THREE.Material).dispose();
          this.rings.splice(i, 1);
          continue;
        }
        const t = r.life / r.maxLife;
        r.mesh.scale.setScalar(0.4 + t * r.maxScale);
        (r.mesh.material as THREE.MeshBasicMaterial).opacity = (1 - t) * 0.9;
      }

      // Update energy projectiles
      for (let i = this.projectiles.length - 1; i >= 0; i--) {
        const pr = this.projectiles[i];
        pr.progress += dt / pr.duration;
        if (pr.progress >= 1) {
          this.projectiles.splice(i, 1);
          pr.onArrive();
        } else {
          pr.mesh.position.lerpVectors(pr.start, pr.end, pr.progress);
          if (pr.spinSpeed) {
            pr.mesh.rotation.z += pr.spinSpeed * dt;
          }
        }
      }

      // Update timed superhero VFX (lightning bolts, web-lines, repulsor beams, magnetic vortexes, claw slashes)
      for (let i = this.timedFx.length - 1; i >= 0; i--) {
        const fx = this.timedFx[i];
        fx.life += dt;
        const t = Math.min(1, fx.life / fx.maxLife);
        fx.onUpdate(t, dt);
        if (fx.life >= fx.maxLife) {
          if (this.vfxFlashOwner === fx.obj) {
            this.vfxFlashOwner = null;
            this.vfxFlashLight.intensity = 0;
          }
          this.fxGroup.remove(fx.obj);
          disposeObject3D(fx.obj);
          this.timedFx.splice(i, 1);
        }
      }

      // Update dynamic Wizard's Chess clash camera
      if (this.camOverride) {
        const lerp = Math.min(1, dt * 5.0);
        if (this.camOverride.active) {
          this.camera.position.lerp(this.camOverride.pos, lerp);
          this.controls.target.lerp(this.camOverride.target, lerp);
        } else if (this.camOverride.returning) {
          this.camera.position.lerp(this.camOverride.savedPos, lerp);
          this.controls.target.lerp(this.camOverride.savedTarget, lerp);
          if (this.camera.position.distanceTo(this.camOverride.savedPos) < 0.08) {
            this.camOverride = null;
          }
        }
      }

      this.controls.update();

      // Keep tabletop panning comfortably bounded over the board & surrounding walnut table
      if (!this.showcaseBpId && !this.arenaPreviewPane && !this.camOverride?.active && !this.camOverride?.returning) {
        const maxPanX = this.boardWidth * 0.6;
        const maxPanZ = this.boardHeight * 0.6;
        const clampedX = THREE.MathUtils.clamp(this.controls.target.x, -maxPanX, maxPanX);
        const clampedZ = THREE.MathUtils.clamp(this.controls.target.z, -maxPanZ, maxPanZ);
        const dx = clampedX - this.controls.target.x;
        const dz = clampedZ - this.controls.target.z;
        if (dx !== 0 || dz !== 0) {
          this.controls.target.x = clampedX;
          this.controls.target.z = clampedZ;
          this.camera.position.x += dx;
          this.camera.position.z += dz;
        }
        this.clampCameraInsideLibrary(this.controls.target, this.camera.position);
      }

      // Micro camera shake on heavy Wizard's Chess impacts!
      if (this.shakeIntensity > 0.002) {
        this.camera.position.x += (Math.random() - 0.5) * this.shakeIntensity;
        this.camera.position.y += (Math.random() - 0.5) * this.shakeIntensity;
        this.shakeIntensity *= Math.pow(0.06, dt);
      } else {
        this.shakeIntensity = 0;
      }

      // Seamless distance-adaptive Desktop LOD:
      //  - Board overview & Arena Preview: crisp UV-textured Medium-Res GLB (~20k tris, full 1024px UV texture!)
      //  - Medium-close zoom (< 10.5) & Clash Camera: seamlessly upgrades to full 45k Studio GLB (LOD0)!
      if (!this.showcaseBpId && this.figuresGroup.visible && this.rigs.size > 0) {
        const camDist = this.camera.position.distanceTo(this.controls.target);
        const wantHigh = Boolean(this.camOverride?.active) || (!this.arenaPreviewPane && camDist < 10.5);
        const wantLod = !this.camOverride?.active && (Boolean(this.arenaPreviewPane) || camDist > 12.2);
        if (wantHigh && this.currentBoardLod !== 0) {
          this.currentBoardLod = 0;
          for (const rig of this.rigs.values()) {
            if (!rig.root.visible) continue;
            if (rig.hasHighDetail()) {
              rig.setLodLevel(0);
            } else {
              const url = rig.blueprint.modelFile;
              const cached = this.loadedModels.get(url);
              if (cached) {
                rig.attachHighDetail(cached);
                rig.setLodLevel(0);
              } else {
                void this.loadModelUrl(url).then((tpl) => {
                  rig.attachHighDetail(tpl);
                  if (this.currentBoardLod === 0) rig.setLodLevel(0);
                }).catch(() => {});
              }
            }
          }
        } else if (wantLod && this.currentBoardLod !== 1) {
          this.currentBoardLod = 1;
          for (const rig of this.rigs.values()) {
            rig.setLodLevel(1);
          }
        }
      }

      // On-demand shadow map updates: 0 shadow passes during idle/orbit, ~18 Hz during active combat/movement!
      if (this.shadowCooldown > 0) this.shadowCooldown -= dt;
      if (this.shadowsDirty || (hasActiveMotion && this.shadowCooldown <= 0)) {
        this.renderer.shadowMap.needsUpdate = true;
        this.shadowsDirty = false;
        this.shadowCooldown = 0.055;
        this.shadowUpdateCount++;
      }

      this.renderer.render(this.scene, this.camera);
    };
    this.animFrameId = requestAnimationFrame(loop);
  }

  public dispose(): void {
    cancelAnimationFrame(this.animFrameId);
    window.removeEventListener('resize', this.handleResize);
    this.resizeObserver?.disconnect();
    this.resizeObserver = null;
    for (const rig of this.showcaseRigCache.values()) rig.dispose();
    this.showcaseRigCache.clear();
    for (const rig of this.rigs.values()) rig.dispose();
    this.rigs.clear();
    this.libraryScenery.disposeContent();
    this.studioEnvMap?.dispose();
    this.dracoLoader.dispose();
    this.controls.dispose();
    this.renderer.dispose();
  }
}
