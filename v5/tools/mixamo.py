"""Converteix els FBX de Mixamo (asset-library/mocap/mixamo) al mateix format que bvh.load: girs i posicions al món, +Y amunt, +Z endavant, [0] = postura en T.
Ús: python v5/tools/mixamo.py   (cal el mòdul bpy)"""
import sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]; SRC = ROOT / "asset-library" / "mocap" / "mixamo"
NAMES = dict(hip="Hips")
def convert(f):
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=str(f)); a = next(o for o in bpy.data.objects if o.type == "ARMATURE"); r = a.animation_data.action.frame_range; N = [b.name for b in a.pose.bones]; C = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0.]]); W = a.matrix_world; R, P = [], []
    def put(M): M = [np.array(W @ m) for m in M]; R.append([C @ (m[:3, :3] / np.linalg.norm(m[:3, :3], axis=0)) for m in M]); P.append([C @ m[:3, 3] for m in M])
    put([a.data.bones[n].matrix_local for n in N])
    for t in range(int(r[0]), int(r[1]) + 1): bpy.context.scene.frame_set(t); put([b.matrix for b in a.pose.bones])
    np.savez_compressed(f.with_suffix(".npz"), names=np.array([n.split(":")[1] for n in N]), R=np.array(R, "f4"), P=np.array(P, "f4")); print(f.stem, len(R) - 1)
if __name__ == "__main__":
    for f in sorted(SRC.glob(sys.argv[1] if len(sys.argv) > 1 else "*.fbx")): convert(f)
