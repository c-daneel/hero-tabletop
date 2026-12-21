import * as THREE from 'three';
import { sound } from '../audio/sound';
import { BaseDialWindow, type BaseDialModifiers } from './dialTexture';
import type { CharacterBlueprint, FigureState } from '../game/types';

export type AnimPose =
  | 'idle'
  | 'walk'
  | 'fly'
  | 'leap'
  | 'melee_windup'
  | 'melee_strike'
  | 'ranged_aim'
  | 'ranged_fire'
  | 'quake_slam'
  | 'hit_flinch'
  | 'ko_fallen';

interface JointRest {
  obj: THREE.Object3D;
  rot: THREE.Euler;
  pos: THREE.Vector3;
}

const JOINT_NAMES = [
  'Pelvis',
  'Torso',
  'Head',
  'CapePivot',
  'ShoulderL',
  'ArmL',
  'ForearmL',
  'ShoulderR',
  'ArmR',
  'ForearmR',
  'HipL',
  'ThighL',
  'ShinL',
  'HipR',
  'ThighR',
  'ShinR',
] as const;

type JointName = (typeof JOINT_NAMES)[number];

/** Shared 360° conical collector collar matching the exact wide 47.6° Oreo bevel in clix_base.glb. */
let sharedBaseCollarGeo: THREE.BufferGeometry | null = null;
function getBaseCollarGeometry(): THREE.BufferGeometry {
  if (sharedBaseCollarGeo) return sharedBaseCollarGeo;

  const z0 = 0.026;
  const r0 = 0.466;
  const z1 = 0.140;
  const r1 = 0.362;
  const dr = r0 - r1;
  const dz = z1 - z0;
  const slant = Math.hypot(dr, dz);
  const cosA = dz / slant;
  const sinA = dr / slant;

  const phiStart = THREE.MathUtils.degToRad(-130);
  const phiSpan = Math.PI * 2;
  const vBot = 0.065;
  const vTop = 0.935;
  const off = 0.0058; // Proud of BaseHousing (0.000), neatly recessed inside chrome bezels (+0.0135) & 180° arc ribs (+0.0095)
  const segs = 96;

  const positions: number[] = [];
  const normals: number[] = [];
  const uvs: number[] = [];
  const indices: number[] = [];

  const rBot = r0 + vBot * (r1 - r0) + off * cosA;
  const yBot = z0 + vBot * (z1 - z0) + off * sinA;
  const rTop = r0 + vTop * (r1 - r0) + off * cosA;
  const yTop = z0 + vTop * (z1 - z0) + off * sinA;

  for (let i = 0; i <= segs; i++) {
    const u = i / segs;
    const phi = phiStart + u * phiSpan;
    const sp = Math.sin(phi);
    const cp = Math.cos(phi);
    const nx = sp * cosA;
    const ny = sinA;
    const nz = cp * cosA;

    // Bottom vertex (v_uv = 0)
    positions.push(rBot * sp, yBot, rBot * cp);
    normals.push(nx, ny, nz);
    uvs.push(u, 0);

    // Top vertex (v_uv = 1)
    positions.push(rTop * sp, yTop, rTop * cp);
    normals.push(nx, ny, nz);
    uvs.push(u, 1);

    if (i < segs) {
      const b0 = i * 2;
      const t0 = b0 + 1;
      const b1 = b0 + 2;
      const t1 = b0 + 3;
      indices.push(b0, b1, t1, b0, t1, t0);
    }
  }

  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  geo.setAttribute('normal', new THREE.Float32BufferAttribute(normals, 3));
  geo.setAttribute('uv', new THREE.Float32BufferAttribute(uvs, 2));
  geo.setIndex(indices);
  sharedBaseCollarGeo = geo;
  return geo;
}

function serializeMods(mods: BaseDialModifiers): string {
  return `${mods.speedDelta ?? 0},${mods.attackDelta ?? 0},${mods.defenseDelta ?? 0},${mods.damageDelta ?? 0},${mods.outwittedPower ?? ''}`;
}

interface PlinthFit {
  cx: number;
  cz: number;
  scale: number;
  maxY: number;
}
const plinthFitCache = new Map<string, PlinthFit>();
let sharedSelHaloGeo: THREE.RingGeometry | null = null;
let sharedTgtHaloGeo: THREE.RingGeometry | null = null;
const WHITE_FLASH_COLOR = new THREE.Color('#ffffff');

function computePlinthFit(bpId: string, charTemplate: THREE.Object3D): PlinthFit {
  const cached = plinthFitCache.get(bpId);
  if (cached) return cached;

  charTemplate.updateMatrixWorld(true);
  let minX = Infinity;
  let maxX = -Infinity;
  let minZ = Infinity;
  let maxZ = -Infinity;
  let maxY = 1.25;
  const pts: Array<[number, number]> = [];
  const v = new THREE.Vector3();

  charTemplate.traverse((child) => {
    if (!(child as THREE.Mesh).isMesh) return;
    const mesh = child as THREE.Mesh;
    const pos = mesh.geometry?.getAttribute('position');
    if (!pos) return;
    for (let i = 0; i < pos.count; i++) {
      v.fromBufferAttribute(pos, i).applyMatrix4(mesh.matrixWorld);
      if (v.y > maxY) maxY = v.y;
      if (v.y < 0.14) {
        if (v.x < minX) minX = v.x;
        if (v.x > maxX) maxX = v.x;
        if (v.z < minZ) minZ = v.z;
        if (v.z > maxZ) maxZ = v.z;
        pts.push([v.x, v.z]);
      }
    }
  });

  let cx = 0;
  let cz = 0;
  let scale = 1.0;
  if (pts.length > 0 && Number.isFinite(minX)) {
    cx = (minX + maxX) * 0.5;
    cz = (minZ + maxZ) * 0.5;
    let rLow = 0;
    for (const [px, pz] of pts) {
      const r = Math.hypot(px - cx, pz - cz);
      if (r > rLow) rLow = r;
    }
    const maxPlinthR = 0.344; // Strictly inside TeamRing (r=0.360) so 360° Oreo collar is 100% unobstructed!
    if (rLow > maxPlinthR) scale = maxPlinthR / rLow;
  }

  const fit: PlinthFit = { cx, cz, scale, maxY: Math.max(1.0, maxY * scale) };
  plinthFitCache.set(bpId, fit);
  return fit;
}

export class MiniatureRig {
  public readonly instanceId: string;
  public readonly blueprint: CharacterBlueprint;
  public readonly isFlyer: boolean;
  public readonly pickHeight: number;
  private readonly isShowcase: boolean;
  private readonly isSpiderMan: boolean;
  private readonly isVenom: boolean;
  public readonly root = new THREE.Group();
  public readonly baseGroup = new THREE.Group();
  public readonly figureGroup = new THREE.Group();

  private readonly joints = new Map<JointName, JointRest>();
  private readonly dialWindow: BaseDialWindow;
  private readonly dialCollarMesh: THREE.Mesh;
  private readonly selectionHalo: THREE.Mesh;
  private readonly targetHalo: THREE.Mesh;
  private readonly tokenMeshes: THREE.Object3D[] = [];
  private readonly tokenDropAnims: number[] = [0, 0];
  private readonly ownedMaterials: THREE.Material[] = [];
  private highDetailObj: THREE.Object3D | null = null;
  private medDetailObj: THREE.Object3D | null = null;
  private activeLod: 0 | 1 = 0;
  private flashMaterialsCloned = false;

  public currentPose: AnimPose = 'idle';
  public poseTime = 0;
  public walkPhase = 0;
  private idleSeed = Math.random() * Math.PI * 2;

  // Mechanical click-dial recoil & rotation state
  private dialSpinVel = 0;
  private dialSpinOffset = 0;
  private hitFlashTimer = 0;
  private originalEmissives: Array<{ mat: THREE.MeshStandardMaterial; color: THREE.Color; intensity: number }> = [];

  public isSelected = false;
  public isTargeted = false;
  public targetRingColor = new THREE.Color('#ef4444');
  private currentClickDisplayed = 0;
  private isKoVisual = false;
  private currentModsKey = '0,0,0,0,';
  private lastMods: BaseDialModifiers = {};

  constructor(
    fig: FigureState,
    blueprint: CharacterBlueprint,
    baseTemplate: THREE.Object3D,
    charTemplate: THREE.Object3D | null,
    tokenTemplate: THREE.Object3D,
    options: { isShowcase?: boolean; medTemplate?: THREE.Object3D | null } = {},
  ) {
    this.instanceId = fig.instanceId;
    this.blueprint = blueprint;
    this.isShowcase = Boolean(options.isShowcase);
    this.isFlyer = blueprint.id === 'hero_ironman' || blueprint.id === 'villain_magneto';
    this.isSpiderMan = blueprint.id === 'hero_spiderman';
    this.isVenom = blueprint.id === 'villain_venom';
    this.root.name = `Rig_${fig.instanceId}`;
    this.root.userData = { figureId: fig.instanceId };

    // 1. Clone Hero-Tabletop Base & tint TeamRing / FrontArrow
    const baseClone = baseTemplate.clone(true);
    const teamColor = new THREE.Color(blueprint.accentColor);
    const secondaryColor = new THREE.Color(blueprint.secondaryColor);
    baseClone.traverse((child) => {
      child.userData.figureId = fig.instanceId;
      if ((child as THREE.Mesh).isMesh) {
        const mesh = child as THREE.Mesh;
        // Only the solid main base housing casts shadow (saves 3 shadow draw calls per miniature with identical shadow!)
        mesh.castShadow = !this.isShowcase && mesh.name.startsWith('BaseHousing');
        mesh.receiveShadow = false;
        if (mesh.name.startsWith('TeamRing')) {
          const mat = (mesh.material as THREE.MeshStandardMaterial).clone();
          mat.color.copy(teamColor);
          mat.emissive.copy(teamColor).multiplyScalar(0.32);
          if ('roughness' in mat) mat.roughness = 0.22;
          mesh.material = mat;
          this.ownedMaterials.push(mat);
        } else if (mesh.name.startsWith('FrontArrow')) {
          const mat = (mesh.material as THREE.MeshStandardMaterial).clone();
          mat.color.copy(secondaryColor);
          mat.emissive.copy(secondaryColor).multiplyScalar(0.35);
          if ('roughness' in mat) mat.roughness = 0.2;
          mesh.material = mat;
          this.ownedMaterials.push(mat);
        }
      }
    });
    this.baseGroup.add(baseClone);
    this.root.add(this.baseGroup);

    // 2. Mount Full 360° Oreo Collector Base Collar (cached GPU texture per hero/click/mods!)
    this.dialWindow = new BaseDialWindow();
    const dialTex = this.dialWindow.renderClick(blueprint, fig.clickIndex, fig.ko, this.lastMods);
    const collarGeo = getBaseCollarGeometry();
    const collarMat = new THREE.MeshBasicMaterial({
      map: dialTex,
      toneMapped: false,
    });
    this.ownedMaterials.push(collarMat);
    this.dialCollarMesh = new THREE.Mesh(collarGeo, collarMat);
    this.dialCollarMesh.userData.figureId = fig.instanceId;
    this.baseGroup.add(this.dialCollarMesh);

    // 3. Attach Sculpted Blender Hero/Villain Miniature (UV-textured Medium-Res Board GLB + Close-Up LOD0 Studio GLB!)
    this.figureGroup.position.set(0, 0.156, 0);
    if (!this.isShowcase && options.medTemplate) {
      const fit = computePlinthFit(`${blueprint.id}_med`, options.medTemplate);
      this.pickHeight = 0.16 + fit.maxY;
      this.activeLod = 1;
      const medClone = options.medTemplate.clone(true);
      medClone.scale.setScalar(fit.scale);
      medClone.position.set(-fit.cx * fit.scale, 0, -fit.cz * fit.scale);
      medClone.traverse((child) => {
        child.userData.figureId = fig.instanceId;
        if ((child as THREE.Mesh).isMesh) {
          const mesh = child as THREE.Mesh;
          mesh.castShadow = true;
          mesh.receiveShadow = false;
        }
      });
      this.medDetailObj = medClone;
      this.figureGroup.add(medClone);
      if (charTemplate) {
        this.attachHighDetail(charTemplate);
      }
    } else if (charTemplate) {
      this.activeLod = 0;
      const fit = computePlinthFit(blueprint.id, charTemplate);
      this.pickHeight = 0.16 + fit.maxY;
      this.attachHighDetail(charTemplate);
    } else {
      this.pickHeight = 1.35;
    }
    this.root.add(this.figureGroup);

    // 4. Physical 3D Action Token Discs (skipped in Showcase where tokens are never shown)
    if (!this.isShowcase) {
      const tokenOffsets = [
        new THREE.Vector3(-0.25, 0.158, -0.19),
        new THREE.Vector3(0.25, 0.158, -0.19),
      ];
      for (let i = 0; i < 2; i++) {
        const tok = tokenTemplate.clone(true);
        tok.position.copy(tokenOffsets[i]);
        tok.visible = false;
        tok.traverse((c) => {
          if ((c as THREE.Mesh).isMesh) {
            const m = c as THREE.Mesh;
            m.castShadow = false;
            if (i === 1) {
              const mat = (m.material as THREE.MeshStandardMaterial).clone();
              mat.color.set('#ef4444');
              mat.emissive.set('#ef4444');
              mat.emissiveIntensity = 1.2;
              m.material = mat;
              this.ownedMaterials.push(mat);
            }
          }
        });
        this.baseGroup.add(tok);
        this.tokenMeshes.push(tok);
      }
    }

    // 5. Crisp Glowing Tabletop Selection & Targeting Halo Rings beneath Base (shared geometries!)
    if (!sharedSelHaloGeo) sharedSelHaloGeo = new THREE.RingGeometry(0.474, 0.526, 48);
    if (!sharedTgtHaloGeo) sharedTgtHaloGeo = new THREE.RingGeometry(0.478, 0.536, 48);
    const selMat = new THREE.MeshBasicMaterial({
      color: blueprint.team === 'heroes' ? '#38bdf8' : '#fb7185',
      transparent: true,
      opacity: 0.92,
      side: THREE.DoubleSide,
    });
    this.ownedMaterials.push(selMat);
    this.selectionHalo = new THREE.Mesh(sharedSelHaloGeo, selMat);
    this.selectionHalo.rotation.x = -Math.PI / 2;
    this.selectionHalo.position.y = 0.012;
    this.selectionHalo.visible = false;
    this.root.add(this.selectionHalo);

    const tgtMat = new THREE.MeshBasicMaterial({
      color: '#ef4444',
      transparent: true,
      opacity: 0.85,
      side: THREE.DoubleSide,
    });
    this.ownedMaterials.push(tgtMat);
    this.targetHalo = new THREE.Mesh(sharedTgtHaloGeo, tgtMat);
    this.targetHalo.rotation.x = -Math.PI / 2;
    this.targetHalo.position.y = 0.015;
    this.targetHalo.visible = false;
    this.root.add(this.targetHalo);

    this.syncActionTokens(fig.actionTokens, false);
  }

  public attachHighDetail(charTemplate: THREE.Object3D): void {
    if (this.highDetailObj) return;
    const charClone = charTemplate.clone(true);
    const fit = computePlinthFit(this.blueprint.id, charTemplate);
    charClone.scale.setScalar(fit.scale);
    charClone.position.set(-fit.cx * fit.scale, 0, -fit.cz * fit.scale);
    charClone.traverse((child) => {
      child.userData.figureId = this.instanceId;
      if ((child as THREE.Mesh).isMesh) {
        const mesh = child as THREE.Mesh;
        // Only the solid main base housing casts shadow (saves 3 shadow draw calls per miniature with identical shadow!)
        mesh.castShadow = !this.isShowcase && mesh.name.startsWith('BaseHousing');
        mesh.receiveShadow = false;
      }
      for (const jName of JOINT_NAMES) {
        if (child.name === jName) {
          this.joints.set(jName, {
            obj: child,
            rot: child.rotation.clone(),
            pos: child.position.clone(),
          });
        }
      }
    });
    charClone.visible = this.activeLod === 0 || !this.medDetailObj;
    this.highDetailObj = charClone;
    this.figureGroup.add(charClone);
    if (this.flashMaterialsCloned) {
      this.cloneFlashOnSubtree(charClone);
    }
  }

  public hasHighDetail(): boolean {
    return this.highDetailObj !== null;
  }

  public setLodLevel(level: 0 | 1): void {
    this.activeLod = level;
    if (level === 0 && this.highDetailObj) {
      this.highDetailObj.visible = true;
      if (this.medDetailObj) this.medDetailObj.visible = false;
    } else if (this.medDetailObj) {
      this.medDetailObj.visible = true;
      if (this.highDetailObj) this.highDetailObj.visible = false;
    } else if (this.highDetailObj) {
      this.highDetailObj.visible = true;
    }
  }

  private cloneFlashOnSubtree(root: THREE.Object3D): void {
    const map = new Map<THREE.Material, THREE.MeshStandardMaterial>();
    const cloneOne = (src: THREE.Material): THREE.Material => {
      if (!src || !('emissive' in src)) return src;
      const std = src as THREE.MeshStandardMaterial;
      let cloned = map.get(src);
      if (!cloned) {
        cloned = std.clone();
        map.set(src, cloned);
        this.ownedMaterials.push(cloned);
        this.originalEmissives.push({
          mat: cloned,
          color: cloned.emissive.clone(),
          intensity: cloned.emissiveIntensity,
        });
      }
      return cloned;
    };
    root.traverse((child) => {
      if (!(child as THREE.Mesh).isMesh) return;
      const mesh = child as THREE.Mesh;
      if (Array.isArray(mesh.material)) {
        mesh.material = mesh.material.map(cloneOne);
      } else if (mesh.material) {
        mesh.material = cloneOne(mesh.material);
      }
    });
  }

  private ensureFlashMaterials(): void {
    if (this.flashMaterialsCloned) return;
    this.flashMaterialsCloned = true;
    if (this.medDetailObj) this.cloneFlashOnSubtree(this.medDetailObj);
    if (this.highDetailObj) this.cloneFlashOnSubtree(this.highDetailObj);
  }

  public setPose(pose: AnimPose): void {
    if (this.currentPose !== pose) {
      this.currentPose = pose;
      this.poseTime = 0;
    }
  }

  /** Visually snaps the physical Hero-Tabletop dial forward 1 click with mechanical ratchet recoil + *CLACK* */
  public triggerDialClick(newClickIndex: number, isKo: boolean): void {
    this.currentClickDisplayed = newClickIndex;
    this.isKoVisual = isKo;
    const tex = this.dialWindow.renderClick(this.blueprint, newClickIndex, isKo, this.lastMods);
    const collarMat = this.dialCollarMesh.material as THREE.MeshBasicMaterial;
    if (collarMat.map !== tex) {
      collarMat.map = tex;
      collarMat.needsUpdate = true;
    }
    this.ensureFlashMaterials();
    this.dialSpinVel = 9.5;
    this.dialSpinOffset = -0.28; // crisp twist-snap impulse!
    this.hitFlashTimer = 0.18;
    sound.playDialClick(isKo);
  }

  public syncDialInstant(clickIndex: number, isKo: boolean, mods: BaseDialModifiers = {}): void {
    const modsKey = serializeMods(mods);
    if (this.currentClickDisplayed !== clickIndex || this.isKoVisual !== isKo || this.currentModsKey !== modsKey) {
      this.currentClickDisplayed = clickIndex;
      this.isKoVisual = isKo;
      this.currentModsKey = modsKey;
      this.lastMods = mods;
      const tex = this.dialWindow.renderClick(this.blueprint, clickIndex, isKo, mods);
      const collarMat = this.dialCollarMesh.material as THREE.MeshBasicMaterial;
      if (collarMat.map !== tex) {
        collarMat.map = tex;
        collarMat.needsUpdate = true;
      }
    }
  }

  public syncActionTokens(count: number, animate = true): void {
    for (let i = 0; i < this.tokenMeshes.length; i++) {
      const shouldShow = i < count;
      const tok = this.tokenMeshes[i];
      if (shouldShow && !tok.visible && animate) {
        this.tokenDropAnims[i] = 1.0;
        sound.playTokenDrop();
      }
      tok.visible = shouldShow;
    }
  }

  public setTargetHighlight(active: boolean, colorHex = '#ef4444'): void {
    this.isTargeted = active;
    this.targetRingColor.set(colorHex);
    (this.targetHalo.material as THREE.MeshBasicMaterial).color.copy(this.targetRingColor);
    this.targetHalo.visible = active;
  }

  private getHoverLift(): number {
    return Math.max(0, this.figureGroup.position.y - 0.156);
  }

  public getWorldChestPosition(): THREE.Vector3 {
    const v = new THREE.Vector3(0, 0.82 + this.getHoverLift(), 0);
    this.root.localToWorld(v);
    return v;
  }

  public getWorldEmitterPosition(): THREE.Vector3 {
    const v = new THREE.Vector3(0, 0.78 + this.getHoverLift(), 0.34);
    this.root.localToWorld(v);
    return v;
  }

  public getWorldLeftEmitterPosition(): THREE.Vector3 {
    const v = new THREE.Vector3(-0.22, 0.80 + this.getHoverLift(), 0.36);
    this.root.localToWorld(v);
    return v;
  }

  public getWorldRightEmitterPosition(): THREE.Vector3 {
    const v = new THREE.Vector3(0.22, 0.80 + this.getHoverLift(), 0.36);
    this.root.localToWorld(v);
    return v;
  }

  public getPaletteColors(): string[] {
    return [this.blueprint.accentColor, this.blueprint.secondaryColor, '#cbd5e1', '#1e293b'];
  }

  private setJointDelta(
    name: JointName,
    rx = 0,
    ry = 0,
    rz = 0,
    px = 0,
    py = 0,
    pz = 0,
    lerpFactor = 0.24,
  ): void {
    const j = this.joints.get(name);
    if (!j) return;
    j.obj.rotation.x = THREE.MathUtils.lerp(j.obj.rotation.x, j.rot.x + rx, lerpFactor);
    j.obj.rotation.y = THREE.MathUtils.lerp(j.obj.rotation.y, j.rot.y + ry, lerpFactor);
    j.obj.rotation.z = THREE.MathUtils.lerp(j.obj.rotation.z, j.rot.z + rz, lerpFactor);
    j.obj.position.x = THREE.MathUtils.lerp(j.obj.position.x, j.pos.x + px, lerpFactor);
    j.obj.position.y = THREE.MathUtils.lerp(j.obj.position.y, j.pos.y + py, lerpFactor);
    j.obj.position.z = THREE.MathUtils.lerp(j.obj.position.z, j.pos.z + pz, lerpFactor);
  }

  public update(dt: number, elapsed: number): void {
    this.poseTime += dt;

    // 1. Update selection & target pulsing halos
    this.selectionHalo.visible = this.isSelected && !this.isKoVisual;
    if (this.selectionHalo.visible) {
      const s = 1.0 + Math.sin(elapsed * 4.5) * 0.045;
      this.selectionHalo.scale.set(s, s, 1);
    }
    if (this.targetHalo.visible) {
      const s = 1.0 + Math.sin(elapsed * 7.0) * 0.07;
      this.targetHalo.scale.set(s, s, 1);
    }

    // 2. Mechanical spring-damper recoil on Clix Base when dial clicks!
    if (Math.abs(this.dialSpinOffset) > 0.001 || Math.abs(this.dialSpinVel) > 0.001) {
      const springK = 190;
      const damp = 16;
      const acc = -springK * this.dialSpinOffset - damp * this.dialSpinVel;
      this.dialSpinVel += acc * dt;
      this.dialSpinOffset += this.dialSpinVel * dt;
      this.baseGroup.rotation.y = this.dialSpinOffset;
    } else if (this.baseGroup.rotation.y !== 0) {
      this.baseGroup.rotation.y = 0;
    }

    // 3. Action token drop-in bounce physics
    for (let i = 0; i < this.tokenMeshes.length; i++) {
      if (this.tokenDropAnims[i] > 0) {
        this.tokenDropAnims[i] = Math.max(0, this.tokenDropAnims[i] - dt * 3.4);
        const t = this.tokenDropAnims[i];
        const bounce = Math.abs(Math.sin(t * Math.PI * 1.5)) * t * 0.42;
        this.tokenMeshes[i].position.y = 0.158 + bounce;
      } else if (this.tokenMeshes[i].position.y !== 0.158) {
        this.tokenMeshes[i].position.y = 0.158;
      }
    }

    // 4. Hit impact emissive flash decay
    if (this.hitFlashTimer > 0) {
      this.hitFlashTimer = Math.max(0, this.hitFlashTimer - dt);
      const flashRatio = this.hitFlashTimer / 0.18;
      for (const item of this.originalEmissives) {
        item.mat.emissive.copy(item.color).lerp(WHITE_FLASH_COLOR, flashRatio * 0.65);
        item.mat.emissiveIntensity = item.intensity + flashRatio * 1.8;
      }
    }

    // 5. Living Miniature Articulated Pose Choreography
    const t = elapsed + this.idleSeed;
    const lerp = Math.min(1, dt * 14);

    if (this.currentPose === 'ko_fallen') {
      // Dramatic Wizard's Chess toppled broken statue pose!
      this.figureGroup.rotation.x = THREE.MathUtils.lerp(this.figureGroup.rotation.x, -1.42, dt * 6.5);
      this.figureGroup.rotation.z = THREE.MathUtils.lerp(this.figureGroup.rotation.z, 0, dt * 6.5);
      this.figureGroup.position.y = THREE.MathUtils.lerp(this.figureGroup.position.y, 0.08, dt * 6.5);
      this.setJointDelta('Torso', -0.25, 0.3, 0.15, 0, 0, 0, lerp);
      this.setJointDelta('ShoulderL', -0.8, 0, -0.5, 0, 0, 0, lerp);
      this.setJointDelta('ShoulderR', -0.5, 0, 0.6, 0, 0, 0, lerp);
      return;
    }

    // Living Hero-Tabletop Statue Choreography (supports BOTH seamless sculpted statues & articulated joints!)
    let targetFigureY = 0.156;
    let targetTiltX = 0;
    let targetTiltY = 0;
    let targetTiltZ = 0;

    if (this.currentPose === 'fly') {
      targetFigureY = 0.24 + Math.sin(t * 4.6) * 0.032;
      targetTiltX = 0.28;
      targetTiltZ = Math.sin(t * 4.2) * 0.10;
    } else if (this.currentPose === 'walk') {
      targetFigureY = 0.156 + Math.abs(Math.sin(t * 11)) * 0.055;
      targetTiltX = 0.10;
      targetTiltZ = Math.sin(t * 11) * 0.07;
    } else if (this.currentPose === 'leap') {
      targetTiltX = 0.24;
    } else if (this.currentPose === 'melee_windup') {
      targetTiltX = -0.22;
      targetTiltY = -0.34;
    } else if (this.currentPose === 'melee_strike' || this.currentPose === 'quake_slam') {
      targetTiltX = 0.28;
      targetTiltY = 0.36;
    } else if (this.currentPose === 'ranged_aim') {
      targetTiltX = 0.05;
    } else if (this.currentPose === 'ranged_fire') {
      targetTiltX = -0.18;
    } else if (this.currentPose === 'hit_flinch') {
      targetTiltX = -0.30;
      targetTiltZ = 0.14;
    } else if (this.currentPose === 'idle') {
      // Subtle living breathing / heroic sway (keeping diorama stands planted flush on the Hero-Tabletop base!)
      targetTiltX = Math.sin(t * 2.1) * 0.018;
      targetTiltZ = Math.sin(t * 1.45) * 0.022;
    }

    this.figureGroup.rotation.x = THREE.MathUtils.lerp(this.figureGroup.rotation.x, targetTiltX, lerp);
    this.figureGroup.rotation.y = THREE.MathUtils.lerp(this.figureGroup.rotation.y, targetTiltY, lerp);
    this.figureGroup.rotation.z = THREE.MathUtils.lerp(this.figureGroup.rotation.z, targetTiltZ, lerp);
    this.figureGroup.position.y = THREE.MathUtils.lerp(this.figureGroup.position.y, targetFigureY, lerp);

    if (this.joints.size === 0) return;

    switch (this.currentPose) {
      case 'idle': {
        const breath = Math.sin(t * 2.4);
        const glance = Math.sin(t * 0.85) * 0.11;

        if (this.isSpiderMan) {
          // Spider-Man: Dynamic crouched athletic web-slinger idle!
          const crouchBounce = Math.sin(t * 2.9) * 0.014;
          this.setJointDelta('Pelvis', 0.22, 0.06, 0, 0, -0.09 + crouchBounce, 0.02, lerp);
          this.setJointDelta('Torso', 0.28 + breath * 0.03, Math.sin(t * 1.4) * 0.07, 0, 0, 0, 0, lerp);
          this.setJointDelta('Head', -0.36 - breath * 0.02, glance * 1.45, 0, 0, 0, 0, lerp);
          this.setJointDelta('CapePivot', 0, 0, 0, 0, 0, 0, lerp);
          this.setJointDelta('ShoulderL', -0.62 + breath * 0.05, 0, -0.26, 0, 0, 0, lerp);
          this.setJointDelta('ForearmL', -0.52, 0, 0, 0, 0, 0, lerp);
          this.setJointDelta('ShoulderR', -0.44 - breath * 0.05, 0, 0.28, 0, 0, 0, lerp);
          this.setJointDelta('ForearmR', -0.68, 0, 0, 0, 0, 0, lerp);
          this.setJointDelta('HipL', -0.52, 0, -0.16, 0, 0, 0, lerp);
          this.setJointDelta('ShinL', 0.82, 0, 0, 0, 0, 0, lerp);
          this.setJointDelta('HipR', -0.34, 0, 0.16, 0, 0, 0, lerp);
          this.setJointDelta('ShinR', 0.58, 0, 0, 0, 0, 0, lerp);
        } else if (this.isFlyer) {
          // Iron Man & Magneto: Regal hovering levitation idle!
          const isMagneto = this.blueprint.id === 'villain_magneto';
          this.setJointDelta('Pelvis', 0.04, 0, 0, 0, breath * 0.008, 0, lerp);
          this.setJointDelta('Torso', -0.04 + breath * 0.025, Math.sin(t * 1.0) * 0.05, 0, 0, 0, 0, lerp);
          this.setJointDelta('Head', 0.04, glance, 0, 0, 0, 0, lerp);
          this.setJointDelta('CapePivot', 0.24 + Math.sin(t * 3.1) * 0.12, 0, 0, 0, 0, 0, lerp);
          this.setJointDelta('ShoulderL', isMagneto ? -0.38 : -0.18 + breath * 0.04, 0, isMagneto ? -0.24 : -0.18, 0, 0, 0, lerp);
          this.setJointDelta('ForearmL', isMagneto ? -0.55 : -0.24, 0, 0, 0, 0, 0, lerp);
          this.setJointDelta('ShoulderR', isMagneto ? -0.42 : -0.22 - breath * 0.04, 0, isMagneto ? 0.24 : 0.18, 0, 0, 0, lerp);
          this.setJointDelta('ForearmR', isMagneto ? -0.58 : -0.28, 0, 0, 0, 0, 0, lerp);
          // Hovering legs: subtle aerial tuck on one knee
          this.setJointDelta('HipL', -0.16, 0, -0.04, 0, 0, 0, lerp);
          this.setJointDelta('ShinL', 0.28, 0, 0, 0, 0, 0, lerp);
          this.setJointDelta('HipR', 0.10, 0, 0.04, 0, 0, 0, lerp);
          this.setJointDelta('ShinR', 0.12, 0, 0, 0, 0, 0, lerp);
        } else if (this.isVenom) {
          // Venom: Predatory hunched symbiote stalk idle!
          this.setJointDelta('Pelvis', 0.12, 0, 0, 0, -0.04 + breath * 0.01, 0, lerp);
          this.setJointDelta('Torso', 0.22 + breath * 0.04, Math.sin(t * 1.2) * 0.06, 0, 0, 0, 0, lerp);
          this.setJointDelta('Head', -0.18, glance * 1.3, 0, 0, 0, 0, lerp);
          this.setJointDelta('ShoulderL', -0.34 + breath * 0.05, 0, -0.22, 0, 0, 0, lerp);
          this.setJointDelta('ForearmL', -0.54, 0, 0, 0, 0, 0, lerp);
          this.setJointDelta('ShoulderR', -0.38 - breath * 0.05, 0, 0.22, 0, 0, 0, lerp);
          this.setJointDelta('ForearmR', -0.58, 0, 0, 0, 0, 0, lerp);
          this.setJointDelta('HipL', -0.18, 0, -0.08, 0, 0, 0, lerp);
          this.setJointDelta('ShinL', 0.30, 0, 0, 0, 0, 0, lerp);
          this.setJointDelta('HipR', -0.12, 0, 0.08, 0, 0, 0, lerp);
          this.setJointDelta('ShinR', 0.24, 0, 0, 0, 0, 0, lerp);
        } else {
          // Thor & Doctor Doom: Commanding heroic/monarchal idle with flowing cape sway
          this.setJointDelta('Pelvis', 0, 0, 0, 0, breath * 0.006, 0, lerp);
          this.setJointDelta('Torso', breath * 0.03, Math.sin(t * 1.1) * 0.04, 0, 0, 0, 0, lerp);
          this.setJointDelta('Head', -breath * 0.02, glance, 0, 0, 0, 0, lerp);
          this.setJointDelta('CapePivot', 0.12 + Math.sin(t * 2.8) * 0.07, 0, 0, 0, 0, 0, lerp);
          this.setJointDelta('ShoulderL', -0.10 + breath * 0.04, 0, -0.05, 0, 0, 0, lerp);
          this.setJointDelta('ForearmL', -0.22, 0, 0, 0, 0, 0, lerp);
          this.setJointDelta('ShoulderR', -0.14 - breath * 0.04, 0, 0.05, 0, 0, 0, lerp);
          this.setJointDelta('ForearmR', -0.28, 0, 0, 0, 0, 0, lerp);
          this.setJointDelta('HipL', 0, 0, 0, 0, 0, 0, lerp);
          this.setJointDelta('ShinL', 0, 0, 0, 0, 0, 0, lerp);
          this.setJointDelta('HipR', 0, 0, 0, 0, 0, 0, lerp);
          this.setJointDelta('ShinR', 0, 0, 0, 0, 0, 0, lerp);
        }
        break;
      }

      case 'fly': {
        // Sleek aerodynamic superhero flight glide (Iron Man & Magneto)
        const isIronMan = this.blueprint.id === 'hero_ironman';
        this.setJointDelta('Pelvis', 0.12, 0, 0, 0, 0.02, 0, 0.3);
        this.setJointDelta('Torso', 0.08, 0, 0, 0, 0, 0, 0.3);
        this.setJointDelta('Head', -0.34, 0, 0, 0, 0, 0, 0.32);
        this.setJointDelta('CapePivot', 0.82 + Math.sin(t * 7.5) * 0.12, 0, 0, 0, 0, 0, 0.3);
        // Iron Man sweeps palms back as jet stabilizers; Magneto sweeps arms majestically out
        this.setJointDelta('ShoulderL', isIronMan ? 0.32 : -0.45, 0, isIronMan ? -0.32 : -0.38, 0, 0, 0, 0.32);
        this.setJointDelta('ForearmL', isIronMan ? -0.10 : -0.32, 0, 0, 0, 0, 0, 0.32);
        this.setJointDelta('ShoulderR', isIronMan ? 0.32 : -0.45, 0, isIronMan ? 0.32 : 0.38, 0, 0, 0, 0.32);
        this.setJointDelta('ForearmR', isIronMan ? -0.10 : -0.32, 0, 0, 0, 0, 0, 0.32);
        this.setJointDelta('HipL', -0.22, 0, 0, 0, 0, 0, 0.3);
        this.setJointDelta('ShinL', 0.42, 0, 0, 0, 0, 0, 0.3);
        this.setJointDelta('HipR', 0.16, 0, 0, 0, 0, 0, 0.3);
        this.setJointDelta('ShinR', 0.12, 0, 0, 0, 0, 0, 0.3);
        break;
      }

      case 'walk': {
        this.walkPhase += dt * 11.5;
        const s = Math.sin(this.walkPhase);
        const c = Math.cos(this.walkPhase);
        const bob = Math.abs(c) * 0.038;
        this.setJointDelta('Pelvis', 0.08, s * 0.08, s * 0.04, 0, bob, 0, 0.35);
        this.setJointDelta('Torso', 0.14, -s * 0.14, 0, 0, 0, 0, 0.35);
        this.setJointDelta('Head', -0.10, s * 0.06, 0, 0, 0, 0, 0.35);
        this.setJointDelta('CapePivot', 0.38 + Math.abs(s) * 0.16, 0, 0, 0, 0, 0, 0.25);

        // Alternating stride legs + knee bends
        this.setJointDelta('HipL', s * 0.56, 0, 0, 0, 0, 0, 0.4);
        this.setJointDelta('ShinL', Math.max(0, -s) * 0.52, 0, 0, 0, 0, 0, 0.4);
        this.setJointDelta('HipR', -s * 0.56, 0, 0, 0, 0, 0, 0.4);
        this.setJointDelta('ShinR', Math.max(0, s) * 0.52, 0, 0, 0, 0, 0, 0.4);

        // Counter-swing arms
        this.setJointDelta('ShoulderL', -s * 0.52 - 0.12, 0, 0, 0, 0, 0, 0.4);
        this.setJointDelta('ForearmL', -0.45, 0, 0, 0, 0, 0, 0.4);
        this.setJointDelta('ShoulderR', s * 0.52 - 0.12, 0, 0, 0, 0, 0, 0.4);
        this.setJointDelta('ForearmR', -0.45, 0, 0, 0, 0, 0, 0.4);
        break;
      }

      case 'leap': {
        this.setJointDelta('Pelvis', 0.28, 0, 0, 0, 0.04, 0, 0.3);
        this.setJointDelta('Torso', 0.22, 0, 0, 0, 0, 0, 0.3);
        this.setJointDelta('CapePivot', 0.72, 0, 0, 0, 0, 0, 0.3);
        this.setJointDelta('HipL', -0.58, 0, 0, 0, 0, 0, 0.3);
        this.setJointDelta('ShinL', 0.85, 0, 0, 0, 0, 0, 0.3);
        this.setJointDelta('HipR', 0.32, 0, 0, 0, 0, 0, 0.3);
        this.setJointDelta('ShinR', 0.45, 0, 0, 0, 0, 0, 0.3);
        this.setJointDelta('ShoulderL', -0.75, 0, -0.35, 0, 0, 0, 0.3);
        this.setJointDelta('ShoulderR', -0.75, 0, 0.35, 0, 0, 0, 0.3);
        break;
      }

      case 'melee_windup': {
        // Coil back dramatically before smashing! (Thor hoists Mjolnir overhead!)
        const isHammer =
          this.blueprint.attackStyle === 'mjolnir_lightning' ||
          this.blueprint.attackStyle === 'sand_hammer' ||
          this.blueprint.attackStyle === 'dragonfang_slash';
        this.setJointDelta('Pelvis', -0.10, -0.38, 0, 0, -0.02, 0, 0.32);
        this.setJointDelta('Torso', -0.18, -0.52, 0, 0, 0, 0, 0.32);
        this.setJointDelta('Head', 0.12, 0.45, 0, 0, 0, 0, 0.32);
        this.setJointDelta('CapePivot', 0.45, 0.25, 0, 0, 0, 0, 0.32);
        this.setJointDelta('ShoulderR', isHammer ? -2.35 : -1.55, 0, 0.42, 0, 0, 0, 0.35);
        this.setJointDelta('ForearmR', -0.65, 0, 0, 0, 0, 0, 0.35);
        this.setJointDelta('ShoulderL', -0.65, 0, -0.25, 0, 0, 0, 0.32);
        this.setJointDelta('ForearmL', -0.55, 0, 0, 0, 0, 0, 0.32);
        this.setJointDelta('HipL', -0.22, 0, 0, 0, 0, 0, 0.3);
        this.setJointDelta('HipR', 0.28, 0, 0, 0, 0, 0, 0.3);
        break;
      }

      case 'melee_strike': {
        // Explosive follow-through punch / Mjolnir slam / Venom dual-claw slash!
        const isDualBlade =
          this.blueprint.attackStyle === 'symbiote_slash' ||
          this.blueprint.attackStyle === 'web_strike' ||
          this.blueprint.attackStyle === 'adamantium_claws' ||
          this.blueprint.attackStyle === 'vibranium_claws' ||
          this.blueprint.attackStyle === 'katana_barrage' ||
          this.blueprint.attackStyle === 'bamf_slash' ||
          this.blueprint.attackStyle === 'dragonfang_slash' ||
          this.blueprint.attackStyle === 'sonic_blitz';
        this.setJointDelta('Pelvis', 0.18, 0.44, 0, 0, -0.03, 0.08, 0.55);
        this.setJointDelta('Torso', 0.34, 0.62, 0, 0, 0, 0, 0.55);
        this.setJointDelta('Head', -0.18, -0.46, 0, 0, 0, 0, 0.55);
        this.setJointDelta('CapePivot', 0.68, -0.28, 0, 0, 0, 0, 0.45);
        this.setJointDelta('ShoulderR', -1.25, 0, -0.35, 0, 0, 0, 0.6);
        this.setJointDelta('ForearmR', -0.12, 0, 0, 0, 0, 0, 0.6);
        this.setJointDelta('ShoulderL', isDualBlade ? -1.35 : 0.45, 0, isDualBlade ? 0.35 : -0.3, 0, 0, 0, 0.55);
        this.setJointDelta('ForearmL', isDualBlade ? -0.15 : -0.5, 0, 0, 0, 0, 0, 0.55);
        this.setJointDelta('HipL', -0.35, 0, 0, 0, 0, 0, 0.45);
        this.setJointDelta('HipR', 0.32, 0, 0, 0, 0, 0, 0.45);
        break;
      }

      case 'ranged_aim': {
        // Brace & extend glowing twin energy blasters / orbs forward!
        this.setJointDelta('Pelvis', -0.06, -0.18, 0, 0, -0.02, 0, 0.3);
        this.setJointDelta('Torso', 0.06, -0.15, 0, 0, 0, 0, 0.3);
        this.setJointDelta('Head', 0, 0.16, 0, 0, 0, 0, 0.3);
        this.setJointDelta('ShoulderR', -1.48, 0, 0.08, 0, 0, 0, 0.36);
        this.setJointDelta('ForearmR', -0.08, 0, 0, 0, 0, 0, 0.36);
        this.setJointDelta('ShoulderL', -1.42, 0, -0.08, 0, 0, 0, 0.36);
        this.setJointDelta('ForearmL', -0.10, 0, 0, 0, 0, 0, 0.36);
        this.setJointDelta('HipL', -0.22, 0, 0, 0, 0, 0, 0.3);
        this.setJointDelta('HipR', 0.22, 0, 0, 0, 0, 0, 0.3);
        break;
      }

      case 'ranged_fire': {
        // Kickback recoil from blast discharge!
        this.setJointDelta('Pelvis', -0.14, 0, 0, 0, -0.02, -0.06, 0.5);
        this.setJointDelta('Torso', -0.22, 0, 0, 0, 0, 0, 0.5);
        this.setJointDelta('CapePivot', 0.62, 0, 0, 0, 0, 0, 0.5);
        this.setJointDelta('ShoulderR', -1.85, 0, 0.22, 0, 0, 0, 0.55);
        this.setJointDelta('ShoulderL', -1.80, 0, -0.22, 0, 0, 0, 0.55);
        break;
      }

      case 'quake_slam': {
        this.setJointDelta('Pelvis', 0.42, 0, 0, 0, -0.12, 0, 0.5);
        this.setJointDelta('Torso', 0.55, 0, 0, 0, 0, 0, 0.5);
        this.setJointDelta('ShoulderL', -1.15, 0, -0.22, 0, 0, 0, 0.55);
        this.setJointDelta('ShoulderR', -1.15, 0, 0.22, 0, 0, 0, 0.55);
        this.setJointDelta('HipL', -0.48, 0, 0, 0, 0, 0, 0.5);
        this.setJointDelta('ShinL', 0.65, 0, 0, 0, 0, 0, 0.5);
        this.setJointDelta('HipR', -0.48, 0, 0, 0, 0, 0, 0.5);
        this.setJointDelta('ShinR', 0.65, 0, 0, 0, 0, 0, 0.5);
        break;
      }

      case 'hit_flinch': {
        // Sharp backward stagger when struck!
        this.setJointDelta('Pelvis', -0.18, 0.14, 0, 0, -0.02, -0.06, 0.55);
        this.setJointDelta('Torso', -0.38, 0.22, 0.10, 0, 0, 0, 0.55);
        this.setJointDelta('Head', -0.30, -0.15, 0, 0, 0, 0, 0.55);
        this.setJointDelta('ShoulderL', -0.45, 0, -0.48, 0, 0, 0, 0.55);
        this.setJointDelta('ShoulderR', -0.45, 0, 0.48, 0, 0, 0, 0.55);
        this.setJointDelta('CapePivot', 0.55, 0, 0, 0, 0, 0, 0.5);
        break;
      }
    }
  }

  public dispose(): void {
    this.dialWindow.dispose();
    for (const m of this.ownedMaterials) {
      m.dispose();
    }
    this.ownedMaterials.length = 0;
    this.originalEmissives.length = 0;
  }
}
