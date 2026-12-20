import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { sound } from '../audio/sound';
import { createBattleMatTexture, createWoodTableTexture, type BaseDialModifiers } from './dialTexture';
import { MiniatureRig } from './MiniatureRig';
import { checkLineOfSight, faceToward, getBlueprint, getFigure } from '../game/engine';
import { ALL_TERRAIN_PROP_IDS, getMapDefinition, resolveTilePropMesh } from '../game/map';
import { ROSTER } from '../game/roster';
import type { CombatEvent, GameState, GridCoord } from '../game/types';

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
  private readonly overlayGroup = new THREE.Group();
  private readonly fxGroup = new THREE.Group();
  private readonly figuresGroup = new THREE.Group();
  private readonly showcaseGroup = new THREE.Group();
  private showcaseRig: MiniatureRig | null = null;
  private showcaseBpId: string | null = null;
  private showcaseRingMat: THREE.MeshBasicMaterial | null = null;
  private showcaseLight: THREE.PointLight | null = null;
  private showcaseYaw = 0;
  private showcasePitch = 0.16;
  private showcaseDist = 8.4;
  private showcasePivotY = 1.05;
  private showcaseAutoRotate = true;
  private showcaseCenterYRatio = 0.28;
  private arenaPreviewPane: { cx: number; cy: number; width: number; height: number } | null = null;
  private arenaPreviewYaw = 0.28;
  private arenaPreviewPitch = 0.66;
  private arenaPreviewDist = 15.2;

  private readonly tileMeshes = new Map<string, THREE.Mesh>();
  private readonly highlightMeshes = new Map<string, THREE.Mesh>();
  private readonly highlightedTileKeys = new Set<string>();
  private readonly pathMarkers: THREE.Mesh[] = [];
  private readonly losGroup = new THREE.Group();
  private readonly hoverTileMesh: THREE.Mesh;
  private keyLight!: THREE.DirectionalLight;

  private readonly rigs = new Map<string, MiniatureRig>();
  private readonly loadedModels = new Map<string, THREE.Object3D>();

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
  private boardWidth = 10;
  private boardHeight = 8;
  private currentState: GameState | null = null;

  constructor(container: HTMLElement) {
    this.container = container;

    // 1. Renderer with soft shadows & filmic tabletop tone mapping
    this.renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    this.renderer.setSize(container.clientWidth, container.clientHeight);
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    this.renderer.toneMapping = THREE.ACESFilmicToneMapping;
    this.renderer.toneMappingExposure = 1.18;
    container.appendChild(this.renderer.domElement);

    // 2. Scene & moody warm-lit game room atmosphere + studio PMREM IBL reflections
    this.scene = new THREE.Scene();
    this.scene.background = new THREE.Color('#0c1018');
    this.scene.fog = new THREE.FogExp2('#0c1018', 0.015);
    const pmrem = new THREE.PMREMGenerator(this.renderer);
    this.scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    this.scene.environmentIntensity = 0.58;
    pmrem.dispose();

    // 3. Camera & Smooth Tabletop OrbitControls (extended far plane for colossal 24x16 arenas!)
    this.camera = new THREE.PerspectiveCamera(42, container.clientWidth / container.clientHeight, 0.1, 240);
    this.camera.position.set(0, 9.6, 10.0);

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    this.controls.enableDamping = true;
    this.controls.dampingFactor = 0.08;
    this.controls.minDistance = 3.2;
    this.controls.maxDistance = 36.0;
    this.controls.maxPolarAngle = Math.PI * 0.455;
    this.controls.minPolarAngle = 0.25;
    this.controls.target.set(0, 0.25, 0.55);
    this.controls.update();

    this.setupLighting();

    this.scene.add(this.boardGroup);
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
    this.showcaseGroup.add(this.showcaseLight);
    const showcaseFill = new THREE.PointLight('#93c5fd', 1.15, 9.5, 1.4);
    showcaseFill.position.set(-2.2, 1.5, 2.0);
    this.showcaseGroup.add(showcaseFill);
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
    // Soft ambient game-room bounce (prevents pitch-black undersides under chests/chins!)
    const hemi = new THREE.HemisphereLight('#dceaff', '#3b2e26', 0.95);
    this.scene.add(hemi);

    // Warm overhead tabletop gaming lamp casting crisp miniature shadows
    const key = new THREE.DirectionalLight('#fff5e4', 2.25);
    this.keyLight = key;
    key.position.set(-4.5, 12.5, 5.5);
    key.castShadow = true;
    key.shadow.mapSize.width = 2048;
    key.shadow.mapSize.height = 2048;
    key.shadow.camera.near = 2;
    key.shadow.camera.far = 36;
    const d = 11.5;
    key.shadow.camera.left = -d;
    key.shadow.camera.right = d;
    key.shadow.camera.top = d;
    key.shadow.camera.bottom = -d;
    key.shadow.bias = -0.0005;
    key.shadow.normalBias = 0.02;
    this.scene.add(key);

    // Soft opposite-side studio fill to sculpt facial planes & abdominal musculature cleanly
    const studioFill = new THREE.DirectionalLight('#c7dcff', 0.85);
    studioFill.position.set(6.0, 4.2, 7.0);
    this.scene.add(studioFill);

    // Cool comic-book rim backlight to pop painted miniature silhouettes!
    const rim = new THREE.DirectionalLight('#7dd3fc', 1.2);
    rim.position.set(6.5, 7.5, -8.5);
    this.scene.add(rim);

    // Subtle warm tabletop accent fill from hero side
    const fill = new THREE.PointLight('#fbbf24', 0.95, 22, 1.4);
    fill.position.set(0, 6.2, 2.0);
    this.scene.add(fill);
  }

  public async loadAllAssets(): Promise<void> {
    const loader = new GLTFLoader();
    const files = [
      './models/clix_base.glb',
      './models/action_token.glb',
      ...ALL_TERRAIN_PROP_IDS.map((id) => `./models/${id}.glb`),
      ...Object.values(ROSTER).map((r) => r.modelFile),
    ];

    const uniqueFiles = Array.from(new Set(files));
    await Promise.all(
      uniqueFiles.map(
        (url) =>
          new Promise<void>((resolve, reject) => {
            loader.load(
              url,
              (gltf) => {
                this.loadedModels.set(url, gltf.scene);
                resolve();
              },
              undefined,
              (err) => reject(new Error(`Failed to load ${url}: ${String(err)}`)),
            );
          }),
      ),
    );
  }

  public gridToWorld(coord: GridCoord, elevation = 0): THREE.Vector3 {
    const x = coord.x - (this.boardWidth - 1) / 2;
    const z = coord.y - (this.boardHeight - 1) / 2;
    const y = elevation > 0 ? ELEVATED_Y : 0;
    return new THREE.Vector3(x, y, z);
  }

  public getTileElevation(coord: GridCoord): number {
    return this.currentState?.tiles[coord.y]?.[coord.x]?.elevation ?? 0;
  }

  public buildFromState(state: GameState): void {
    this.currentState = state;
    this.boardWidth = state.width;
    this.boardHeight = state.height;

    // Clear previous board & rigs cleanly
    this.boardGroup.clear();
    this.tileMeshes.clear();
    this.highlightMeshes.clear();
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

    // 1. Rich Walnut Gaming Table Surface scaled cleanly from Small 8x6 up to Colossal 24x16 arenas
    const woodTex = createWoodTableTexture();
    const tableW = Math.max(24, state.width + 14);
    const tableD = Math.max(18, state.height + 10);
    const tableMesh = new THREE.Mesh(
      new THREE.BoxGeometry(tableW, 0.6, tableD),
      new THREE.MeshStandardMaterial({
        map: woodTex,
        roughness: 0.56,
        metalness: 0.08,
      }),
    );
    tableMesh.position.set(0, -0.42, 0);
    tableMesh.receiveShadow = true;
    this.boardGroup.add(tableMesh);

    // 2. Beveled Matte-Black & Theme-Accented Tabletop Game Board Frame
    const frameW = state.width + 0.56;
    const frameH = state.height + 0.56;
    const frameMesh = new THREE.Mesh(
      new THREE.BoxGeometry(frameW, 0.24, frameH),
      new THREE.MeshStandardMaterial({
        color: '#111622',
        roughness: 0.42,
        metalness: 0.35,
      }),
    );
    frameMesh.position.set(0, -0.135, 0);
    frameMesh.receiveShadow = true;
    frameMesh.castShadow = true;
    this.boardGroup.add(frameMesh);

    // Theme-matched brushed metallic outer tabletop accent lip
    const trimMat = new THREE.MeshStandardMaterial({
      color: mapDef.trimColor,
      metalness: 0.78,
      roughness: 0.30,
    });
    const trimBars: Array<[number, number, number, number, number]> = [
      [frameW + 0.06, 0.04, 0.05, 0, -frameH / 2 - 0.01],
      [frameW + 0.06, 0.04, 0.05, 0, frameH / 2 + 0.01],
      [0.05, 0.04, frameH + 0.06, -frameW / 2 - 0.01, 0],
      [0.05, 0.04, frameH + 0.06, frameW / 2 + 0.01, 0],
    ];
    for (const [w, h, d, x, z] of trimBars) {
      const bar = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), trimMat);
      bar.position.set(x, -0.02, z);
      this.boardGroup.add(bar);
    }

    // 3. Bespoke Painted Hero-Tabletop Battle Mat Surface for Selected Custom Map
    const matTex = createBattleMatTexture(state.width, state.height, mapDef.theme);
    const battleMatMesh = new THREE.Mesh(
      new THREE.PlaneGeometry(state.width, state.height),
      new THREE.MeshStandardMaterial({
        map: matTex,
        roughness: 0.78,
        metalness: 0.05,
      }),
    );
    battleMatMesh.rotation.x = -Math.PI / 2;
    battleMatMesh.position.y = 0.0;
    battleMatMesh.receiveShadow = true;
    this.boardGroup.add(battleMatMesh);

    // 4. Interactive Invisible Tile Click Proxies + Blender 3D Terrain Diorama Props!
    const clickGeo = new THREE.PlaneGeometry(0.96, 0.96);
    const elevClickGeo = new THREE.BoxGeometry(0.98, ELEVATED_Y + 0.02, 0.98);
    const clickMat = new THREE.MeshBasicMaterial({ visible: false });
    const hlGeo = new THREE.PlaneGeometry(0.90, 0.90);

    for (let y = 0; y < state.height; y++) {
      for (let x = 0; x < state.width; x++) {
        const tile = state.tiles[y][x];
        const isElev = tile.terrain === 'elevated';
        const pos = this.gridToWorld({ x, y }, isElev ? tile.elevation : 0);
        const key = `${x},${y}`;

        // Raycast pick mesh (full 3D box for elevated rooftops so clicking front/side walls works!)
        const pick = isElev
          ? new THREE.Mesh(elevClickGeo, clickMat)
          : new THREE.Mesh(clickGeo, clickMat);
        if (isElev) {
          pick.position.set(pos.x, (ELEVATED_Y + 0.02) * 0.5, pos.z);
        } else {
          pick.rotation.x = -Math.PI / 2;
          pick.position.set(pos.x, 0.01, pos.z);
        }
        pick.userData = { tileCoord: { x, y } };
        this.boardGroup.add(pick);
        this.tileMeshes.set(key, pick);

        // Tactical highlight overlay quad (initially hidden)
        const hlMat = new THREE.MeshBasicMaterial({
          color: '#38bdf8',
          transparent: true,
          opacity: 0.34,
          side: THREE.DoubleSide,
          depthWrite: false,
        });
        const hl = new THREE.Mesh(hlGeo, hlMat);
        hl.rotation.x = -Math.PI / 2;
        hl.position.set(pos.x, pos.y + 0.022, pos.z);
        hl.visible = false;
        this.overlayGroup.add(hl);
        this.highlightMeshes.set(key, hl);

        // Place bespoke map-tailored Blender terrain prop
        const resolvedProp = resolveTilePropMesh(state.mapId, tile.propVariant, x, y);
        if (resolvedProp) {
          const template = this.loadedModels.get(`./models/${resolvedProp.meshId}.glb`);
          if (template) {
            const prop = template.clone(true);
            prop.position.set(pos.x, 0, pos.z);
            prop.rotation.y = resolvedProp.rotY;
            prop.traverse((c) => {
              if ((c as THREE.Mesh).isMesh) {
                const m = c as THREE.Mesh;
                m.castShadow = true;
                m.receiveShadow = true;
              }
            });
            this.boardGroup.add(prop);
          }
        }
      }
    }

    // 5. Spawn All 6 Articulated Living Miniatures on Hero-Tabletop Bases!
    const baseTemplate = this.loadedModels.get('./models/clix_base.glb')!;
    const tokenTemplate = this.loadedModels.get('./models/action_token.glb')!;

    for (const fig of state.figures) {
      const bp = getBlueprint(fig);
      const charTemplate = this.loadedModels.get(bp.modelFile)!;
      const rig = new MiniatureRig(fig, bp, baseTemplate, charTemplate, tokenTemplate);
      const pos = this.gridToWorld(fig.pos, state.tiles[fig.pos.y][fig.pos.x].elevation);
      rig.root.position.copy(pos);
      rig.root.rotation.y = fig.facing;
      rig.root.visible = !fig.ko;
      this.figuresGroup.add(rig.root);
      this.rigs.set(fig.instanceId, rig);
    }
  }

  public resetCamera(): void {
    this.camOverride = null;
    if (this.showcaseBpId) {
      this.showcaseYaw = 0;
      this.showcasePitch = 0.16;
      this.showcaseDist = 8.4;
      this.applyShowcaseCamera();
      return;
    }
    if (this.arenaPreviewPane) {
      this.arenaPreviewYaw = 0.28;
      this.arenaPreviewPitch = 0.66;
      this.arenaPreviewDist = this.getDefaultArenaPreviewDist();
      this.applyArenaPreviewCamera();
      return;
    }
    this.camera.clearViewOffset();
    // Scale camera framing smoothly from compact 8x6 alleys up to XL 14x10 arenas
    const scale = Math.max(this.boardWidth / 10, this.boardHeight / 8);
    this.camera.position.set(0, 9.6 * scale, 10.0 * scale);
    this.controls.target.set(0, 0.25, 0.55 * scale);
    this.controls.update();
  }

  private getDefaultArenaPreviewDist(): number {
    const w = Math.max(1, this.container.clientWidth);
    const paneW = this.arenaPreviewPane ? Math.max(300, this.arenaPreviewPane.width) : w;
    const widthFactor = Math.min(1.55, Math.max(1.0, (w * 0.72) / paneW));
    const boardScale = Math.max(this.boardWidth / 10, this.boardHeight / 8);
    return 14.6 * boardScale * widthFactor;
  }

  private applyShowcaseCamera(): void {
    const w = Math.max(1, this.container.clientWidth);
    const h = Math.max(1, this.container.clientHeight);
    const pivotY = this.showcasePivotY;
    const cp = Math.cos(this.showcasePitch);
    const ex = this.showcaseDist * cp * Math.sin(this.showcaseYaw);
    const ey = pivotY + this.showcaseDist * Math.sin(this.showcasePitch);
    const ez = this.showcaseDist * cp * Math.cos(this.showcaseYaw);
    this.camera.aspect = w / h;
    // Shift lens vertically so the true 3D orbit pivot stays centered in the open upper showcase window!
    const yOff = Math.round(h * (0.5 - this.showcaseCenterYRatio));
    this.camera.setViewOffset(w, h, 0, yOff, w, h);
    this.camera.position.set(ex, ey, ez);
    this.controls.target.set(0, pivotY, 0);
    this.camera.lookAt(0, pivotY, 0);
  }

  public setShowcaseView(yaw: number, pitch: number, dist: number, pivotY = 1.05, centerYRatio?: number): void {
    this.showcaseYaw = yaw;
    this.showcasePitch = pitch;
    this.showcaseDist = dist;
    this.showcasePivotY = pivotY;
    if (centerYRatio !== undefined) this.showcaseCenterYRatio = centerYRatio;
    if (this.showcaseBpId) this.applyShowcaseCamera();
  }

  private applyArenaPreviewCamera(): void {
    if (!this.arenaPreviewPane) return;
    const w = Math.max(1, this.container.clientWidth);
    const h = Math.max(1, this.container.clientHeight);
    const pivotY = 0.22;
    const cp = Math.cos(this.arenaPreviewPitch);
    const ex = this.arenaPreviewDist * cp * Math.sin(this.arenaPreviewYaw);
    const ey = pivotY + this.arenaPreviewDist * Math.sin(this.arenaPreviewPitch);
    const ez = this.arenaPreviewDist * cp * Math.cos(this.arenaPreviewYaw);
    this.camera.aspect = w / h;
    const xOff = Math.round(w * 0.5 - this.arenaPreviewPane.cx);
    const yOff = Math.round(h * 0.5 - this.arenaPreviewPane.cy);
    this.camera.setViewOffset(w, h, xOff, yOff, w, h);
    this.camera.position.set(ex, ey, ez);
    this.controls.target.set(0, pivotY, 0);
    this.camera.lookAt(0, pivotY, 0);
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
    }
    this.applyArenaPreviewCamera();
  }

  public orbitArenaPreview(deltaYaw: number, deltaPitch: number): void {
    this.arenaPreviewYaw += deltaYaw;
    this.arenaPreviewPitch = Math.max(0.24, Math.min(1.42, this.arenaPreviewPitch + deltaPitch));
    if (this.arenaPreviewPane) this.applyArenaPreviewCamera();
  }

  public zoomArenaPreview(deltaDist: number): void {
    const minD = 7.2;
    const maxD = Math.max(28.0, this.getDefaultArenaPreviewDist() * 1.65);
    this.arenaPreviewDist = Math.max(minD, Math.min(maxD, this.arenaPreviewDist + deltaDist));
    if (this.arenaPreviewPane) this.applyArenaPreviewCamera();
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
      this.showcaseGroup.remove(this.showcaseRig.root);
      this.showcaseRig = null;
    }

    this.showcaseBpId = blueprintId;

    if (!blueprintId) {
      this.showcaseGroup.visible = false;
      this.boardGroup.visible = true;
      this.overlayGroup.visible = true;
      this.figuresGroup.visible = true;
      this.fxGroup.visible = true;
      this.losGroup.visible = true;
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
    const baseTemplate = this.loadedModels.get('./models/clix_base.glb');
    const tokenTemplate = this.loadedModels.get('./models/action_token.glb');
    const charTemplate = bp ? this.loadedModels.get(bp.modelFile) : undefined;
    if (!bp || !baseTemplate || !tokenTemplate || !charTemplate) return;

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

    const rig = new MiniatureRig(previewFig, bp, baseTemplate, charTemplate, tokenTemplate);
    rig.root.position.set(0, 0.01, 0);
    rig.root.scale.setScalar(1.02);
    rig.root.rotation.y = 0;
    this.showcaseRig = rig;
    this.showcaseGroup.add(rig.root);

    if (this.showcaseRingMat) this.showcaseRingMat.color.set(bp.accentColor);
    if (this.showcaseLight) this.showcaseLight.color.set(bp.accentColor);

    this.boardGroup.visible = false;
    this.overlayGroup.visible = false;
    this.figuresGroup.visible = false;
    this.fxGroup.visible = false;
    this.losGroup.visible = false;
    this.showcaseGroup.visible = true;
    this.controls.enabled = false;
    this.camOverride = null;
    this.applyShowcaseCamera();
  }

  public orbitShowcase(deltaYaw: number, deltaPitch: number): void {
    this.showcaseYaw += deltaYaw;
    this.showcasePitch = Math.max(-0.68, Math.min(1.42, this.showcasePitch + deltaPitch));
    if (this.showcaseBpId) this.applyShowcaseCamera();
  }

  public zoomShowcase(deltaDist: number): void {
    this.showcaseDist = Math.max(3.4, Math.min(11.0, this.showcaseDist + deltaDist));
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

  /** Read-only QA projection helper for automated visual/E2E click tests */
  public getQaViewport(): {
    rectW: number;
    rectH: number;
    canvasW: number;
    canvasH: number;
    dpr: number;
    glError: number;
    loadedModelCount: number;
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
    let wy = tile.terrain === 'elevated' ? ELEVATED_Y : 0;
    let wz = p.z;
    if (tile.terrain === 'elevated') {
      if (part === 'frontWall') {
        wy = ELEVATED_Y * 0.45;
        wz = p.z + 0.46;
      } else if (part === 'innerWall') {
        wy = ELEVATED_Y * 0.48;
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

  public showTileHighlights(coords: GridCoord[], colorHex: string, opacity = 0.36): void {
    this.clearHighlights();
    const color = new THREE.Color(colorHex);
    for (const c of coords) {
      const key = `${c.x},${c.y}`;
      const mesh = this.highlightMeshes.get(key);
      if (!mesh) continue;
      const mat = mesh.material as THREE.MeshBasicMaterial;
      mat.color.copy(color);
      mat.opacity = opacity;
      mesh.visible = true;
      this.highlightedTileKeys.add(key);
    }
  }

  public clearHighlights(): void {
    this.highlightedTileKeys.clear();
    for (const mesh of this.highlightMeshes.values()) {
      mesh.visible = false;
    }
    this.clearPathPreview();
  }

  public showPathPreview(path: GridCoord[] | null, colorHex = '#38bdf8'): void {
    this.clearPathPreview();
    if (!path || path.length < 2) return;
    const mat = new THREE.MeshBasicMaterial({ color: colorHex, transparent: true, opacity: 0.85 });
    const dotGeo = new THREE.CircleGeometry(0.14, 16);

    for (let i = 1; i < path.length; i++) {
      const c = path[i];
      const elev = this.getTileElevation(c);
      const pos = this.gridToWorld(c, elev);
      const dot = new THREE.Mesh(dotGeo, mat);
      dot.rotation.x = -Math.PI / 2;
      dot.position.set(pos.x, pos.y + 0.032, pos.z);
      this.overlayGroup.add(dot);
      this.pathMarkers.push(dot);
    }
  }

  public clearPathPreview(): void {
    for (const m of this.pathMarkers) {
      this.overlayGroup.remove(m);
      m.geometry.dispose();
    }
    this.pathMarkers.length = 0;
  }

  /** Renders live 3D Line-of-Sight laser sightline between attacker and target */
  public showLineOfSight(state: GameState, fromId: string, toId: string): void {
    this.clearLoS();
    const fromFig = getFigure(state, fromId);
    const toFig = getFigure(state, toId);
    const fromRig = this.rigs.get(fromId);
    const toRig = this.rigs.get(toId);
    if (!fromFig || !toFig || !fromRig || !toRig) return;

    const los = checkLineOfSight(state, fromFig.pos, toFig.pos, new Set([fromId]));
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

  public clearLoS(): void {
    while (this.losGroup.children.length > 0) {
      const child = this.losGroup.children[0] as THREE.Mesh;
      this.losGroup.remove(child);
      child.geometry?.dispose();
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
    const geo = new THREE.DodecahedronGeometry(size, 0);
    for (let i = 0; i < count; i++) {
      const color = colors[i % colors.length];
      const mat = new THREE.MeshStandardMaterial({
        color,
        emissive: color,
        emissiveIntensity: 0.8,
        roughness: 0.3,
      });
      const mesh = new THREE.Mesh(geo, mat);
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
    const geos = [
      new THREE.TetrahedronGeometry(0.11, 0),
      new THREE.BoxGeometry(0.12, 0.07, 0.09),
      new THREE.OctahedronGeometry(0.085, 0),
    ];

    for (let i = 0; i < 24; i++) {
      const geo = geos[i % geos.length];
      const color = palette[i % palette.length];
      const mat = new THREE.MeshStandardMaterial({
        color,
        roughness: 0.34,
        metalness: 0.25,
      });
      const mesh = new THREE.Mesh(geo, mat);
      mesh.castShadow = true;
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
    const geo = new THREE.RingGeometry(0.28, 0.44, 32);
    const mat = new THREE.MeshBasicMaterial({
      color: colorHex,
      transparent: true,
      opacity: 0.92,
      side: THREE.DoubleSide,
    });
    const mesh = new THREE.Mesh(geo, mat);
    mesh.rotation.x = -Math.PI / 2;
    mesh.position.copy(origin);
    mesh.position.y += 0.06;
    this.fxGroup.add(mesh);
    this.rings.push({ mesh, life: 0, maxLife: duration, maxScale });
  }

  private spawnMetallicShrapnel(origin: THREE.Vector3, count = 18): void {
    const geos = [
      new THREE.TetrahedronGeometry(0.085, 0),
      new THREE.BoxGeometry(0.11, 0.04, 0.07),
      new THREE.OctahedronGeometry(0.07, 0),
    ];
    const steelColors = ['#e2e8f0', '#94a3b8', '#cbd5e1', '#d946ef', '#dc2626'];
    for (let i = 0; i < count; i++) {
      const geo = geos[i % geos.length];
      const isEnergy = i % 5 >= 3;
      const color = steelColors[i % steelColors.length];
      const mat = new THREE.MeshStandardMaterial({
        color,
        metalness: isEnergy ? 0.35 : 0.92,
        roughness: isEnergy ? 0.25 : 0.18,
        emissive: isEnergy ? color : '#475569',
        emissiveIntensity: isEnergy ? 1.1 : 0.2,
      });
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

    let flashLight: THREE.PointLight | null = null;
    if (opts?.flashLight !== false) {
      flashLight = new THREE.PointLight(colorHex, 6.5, 7.5, 1.5);
      flashLight.position.copy(end).add(new THREE.Vector3(0, 0.6, 0));
      group.add(flashLight);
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
        if (flashLight) flashLight.intensity = 6.5 * fade * flicker;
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
    const path = evt.path;
    if (!rig || !path || path.length < 2) return;

    const heavy =
      rig.blueprint.id === 'hero_thor' ||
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

    // Iron Man & Magneto: Sleek Banking Hover-Flight Glide!
    if (rig.isFlyer) {
      rig.setPose('fly');
      sound.playFlightWhoosh(isMagneto);
      const trailColors = isMagneto ? ['#d946ef', '#dc2626', '#cbd5e1'] : ['#22d3ee', '#facc15', '#ffffff'];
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
      } else if (style === 'infinity_beam' || style === 'cosmic_surf') {
        // Thanos / Silver Surfer: Prismatic Infinity or Power Cosmic Beam!
        await this.spawnRepulsorAndUnibeam(leftStart, rightStart, chestStart, endPt, Boolean(evt.hit));
        this.spawnMagneticVortex(endPt, evt.hit ? 1.8 : 1.0, 0.56);
        const cols =
          style === 'cosmic_surf'
            ? ['#e0f2fe', '#38bdf8', '#cbd5e1', '#ffffff']
            : ['#a855f7', '#3b82f6', '#ef4444', '#f97316', '#22c55e', '#facc15'];
        this.spawnSparks(endPt, cols, evt.hit ? 34 : 14, 5.2, 0.065);
        if (evt.hit) {
          this.shakeIntensity = evt.isCritHit ? 0.42 : 0.28;
          this.spawnShockwave(defenderRig.root.position, style === 'cosmic_surf' ? '#38bdf8' : '#eab308', 2.1, 0.52);
        }
      } else if (style === 'optic_blast' || style === 'solar_beam' || style === 'photon_blast') {
        // Cyclops ruby-quartz visor beam / Vision Mind-Stone solar beam / Captain Marvel photon blast!
        const beamCol = style === 'optic_blast' ? '#ef4444' : '#facc15';
        const coreCol = style === 'optic_blast' ? '#fca5a5' : '#fef9c3';
        await this.fireProjectile(startPt, endPt, beamCol, coreCol, 0.20, false);
        this.spawnShockwave(defenderRig.root.position, beamCol, evt.hit ? 1.85 : 1.0, 0.45);
        this.spawnSparks(endPt, [beamCol, coreCol, '#ffffff'], evt.hit ? 28 : 12, 4.6, 0.055);
        if (evt.hit) this.shakeIntensity = evt.isCritHit ? 0.34 : 0.22;
      } else if (style === 'psychic_wave' || style === 'hex_chaos') {
        // Professor X telepathic waves / Scarlet Witch crimson chaos hex!
        const c1 = style === 'psychic_wave' ? '#38bdf8' : '#ec4899';
        const c2 = style === 'psychic_wave' ? '#facc15' : '#dc2626';
        await this.fireProjectile(startPt, endPt, c1, c2, 0.25, true);
        this.spawnMagneticVortex(endPt, evt.hit ? 1.65 : 0.95, 0.52);
        this.spawnShockwave(defenderRig.root.position, c1, evt.hit ? 1.8 : 1.0, 0.46);
        this.spawnSparks(endPt, [c1, c2, '#ffffff'], evt.hit ? 24 : 10, 4.2, 0.05);
        if (evt.hit) this.shakeIntensity = evt.isCritHit ? 0.30 : 0.18;
      } else if (style === 'phoenix_fire' || style === 'heavy_cannon' || style === 'quad_blasters') {
        // Jean Grey Phoenix Fire / Rocket Heavy Plasma Cannon / Star-Lord Twin Quad Blasters!
        const c1 = style === 'quad_blasters' ? '#38bdf8' : '#f97316';
        const c2 = style === 'phoenix_fire' ? '#facc15' : '#ef4444';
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
        style === 'beast_pounce';
      const impactPt = defenderRig.getWorldChestPosition();

      if (evt.hit) {
        sound.playMeleeImpact(heavy);
        this.shakeIntensity = evt.isCritHit ? 0.36 : heavy ? 0.26 : 0.16;

        if (style === 'mjolnir_lightning' || style === 'lightning_tempest') {
          // Thor / Storm: Overhead sky-to-ground jagged blue Lightning Bolt crashes down!
          sound.playThunderStrike();
          this.spawnSkyLightningStrike(defenderRig.root.position, Boolean(evt.isCritHit));
        } else if (style === 'gamma_smash' || style === 'vine_smash') {
          // Hulk / Groot: Colossal Earth-Shatter!
          sound.playThunderStrike();
          this.shakeIntensity = evt.isCritHit ? 0.44 : 0.34;
          this.spawnShockwave(defenderRig.root.position, '#22c55e', 2.2, 0.52);
          this.spawnShockwave(defenderRig.root.position, '#a3e635', 1.4, 0.38);
          this.spawnSparks(impactPt, ['#22c55e', '#a3e635', '#92400e', '#94a3b8'], 32, 5.4, 0.065);
        } else if (
          style === 'adamantium_claws' ||
          style === 'vibranium_claws' ||
          style === 'katana_barrage' ||
          style === 'bamf_slash' ||
          style === 'beast_pounce'
        ) {
          // Claw / Katana / BAMF melee slash burst!
          sound.playEnergyBlast(style);
          await this.spawnSymbioteSlash(attackerRig.getWorldChestPosition(), impactPt, false, true);
          const slashCols =
            style === 'vibranium_claws'
              ? ['#a855f7', '#e2e8f0', '#ffffff', '#c084fc']
              : style === 'bamf_slash'
              ? ['#a855f7', '#ec4899', '#dc2626', '#ffffff']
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
        } else if (style === 'infinity_beam' || style === 'cosmic_surf' || style === 'photon_blast' || style === 'solar_beam') {
          // Cosmic / Binary / Solar Haymaker!
          sound.playEnergyBlast(style);
          this.spawnShockwave(defenderRig.root.position, style === 'cosmic_surf' ? '#38bdf8' : '#eab308', 2.0, 0.48);
          this.spawnSparks(impactPt, ['#a855f7', '#38bdf8', '#facc15', '#ffffff'], 28, 5.0, 0.06);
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

    // 2. Outcome Callouts & Defender Reaction!
    const calloutPos = defenderRig.root.position.clone().add(new THREE.Vector3(0, 1.42, 0));

    if (evt.isCritMiss) {
      this.emitCallout(attackerRig.root.position.clone().add(new THREE.Vector3(0, 1.45, 0)), 'CRIT MISS! -1', '#f87171', true);
      await this.animateDialClicks(attackerRig, attacker.clickIndex - 1, attacker.clickIndex, attacker.ko);
      if (attacker.ko) await this.animateKO(state, attackerRig);
      attackerRig.setPose('idle');
      return;
    }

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
    this.emitCallout(
      tRig.root.position.clone().add(new THREE.Vector3(0, 1.45, 0)),
      isOutwit ? 'OUTWITTED!' : 'PERPLEXED!',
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
    await sleep(180);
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

  private pickUnderPointer(): { coord: GridCoord | null; figureId: string | null } {
    this.raycaster.setFromCamera(this.pointer, this.camera);

    // 1. Check board squares (elevated rooftops use full 3D boxes; street tiles use ground planes)
    const tileHits = this.raycaster.intersectObjects(Array.from(this.tileMeshes.values()), false);
    const hitCoord = tileHits.length > 0 ? (tileHits[0].object.userData.tileCoord as GridCoord) : null;

    // During movement selection, prioritize glowing reachable destination tiles even behind tall miniatures!
    if (hitCoord && this.highlightedTileKeys.has(`${hitCoord.x},${hitCoord.y}`)) {
      return { coord: hitCoord, figureId: null };
    }

    // 2. Check live miniatures so clicking a hero feels effortless
    const visibleRigs = Array.from(this.rigs.values())
      .filter((r) => r.root.visible)
      .map((r) => r.root);
    const figHits = this.raycaster.intersectObjects(visibleRigs, true);
    if (figHits.length > 0) {
      let obj: THREE.Object3D | null = figHits[0].object;
      while (obj) {
        if (obj.userData?.figureId) {
          const figId = obj.userData.figureId as string;
          const fig = this.currentState ? getFigure(this.currentState, figId) : undefined;
          return { coord: fig ? fig.pos : null, figureId: figId };
        }
        obj = obj.parent;
      }
    }

    if (hitCoord) {
      const fig = this.currentState?.figures.find((f) => !f.ko && f.pos.x === hitCoord.x && f.pos.y === hitCoord.y);
      return { coord: hitCoord, figureId: fig ? fig.instanceId : null };
    }

    return { coord: null, figureId: null };
  }

  private bindEvents(): void {
    const dom = this.renderer.domElement;

    dom.addEventListener('pointerdown', (e) => {
      this.pointerDownPos = { x: e.clientX, y: e.clientY };
    });

    dom.addEventListener('pointermove', (e) => {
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
      if (e.button !== 0) return;
      const dist = Math.hypot(e.clientX - this.pointerDownPos.x, e.clientY - this.pointerDownPos.y);
      if (dist > 6) return; // Was an orbit drag, not a click!

      this.updatePointer(e);
      const { coord, figureId } = this.pickUnderPointer();
      if (figureId) {
        this.onFigureClick?.(figureId);
      } else if (coord) {
        this.onTileClick?.(coord);
      }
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

      // Update all articulated miniatures
      for (const rig of this.rigs.values()) {
        if (rig.root.visible) {
          rig.update(dt, elapsed);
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
          r.mesh.geometry.dispose();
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

      // Micro camera shake on heavy Wizard's Chess impacts!
      if (this.shakeIntensity > 0.002) {
        this.camera.position.x += (Math.random() - 0.5) * this.shakeIntensity;
        this.camera.position.y += (Math.random() - 0.5) * this.shakeIntensity;
        this.shakeIntensity *= Math.pow(0.06, dt);
      } else {
        this.shakeIntensity = 0;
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
    this.controls.dispose();
    this.renderer.dispose();
  }
}
