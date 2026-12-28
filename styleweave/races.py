"""What the game knows about its races: how a head or a body changes from one to the other, which skeleton a hairstyle uses, who owns its materials. Everything is read from the installation of the user."""
import re, struct
from functools import lru_cache
import numpy as np
from . import hktag, sqpack
RACES = {'0201': 'Midlander women', '0101': 'Midlander men', '0401': 'Highlander women', '0301': 'Highlander men', '0601': 'Elezen women', '0501': 'Elezen men', '0801': 'Miqo’te women', '0701': 'Miqo’te men', '1001': 'Roegadyn women', '0901': 'Roegadyn men', '1201': 'Lalafell women', '1101': 'Lalafell men', '1401': 'Au Ra women', '1301': 'Au Ra men', '1601': 'Hrothgar women', '1501': 'Hrothgar men', '1801': 'Viera women', '1701': 'Viera men'}
NAMES = {'01': 'Midlander', '03': 'Highlander', '05': 'Elezen', '07': 'Miqote', '09': 'Roegadyn', '11': 'Lalafell', '13': 'AuRa', '15': 'Hrothgar', '17': 'Viera'}       # as written in a Penumbra pack
def woman(r): return int(r[:2]) % 2 == 0
def FAMILY(r): return (int(r[:2]) - 1) // 2       # the same for the women and the men of a race
def for_penumbra(r): return dict(Gender='Female' if woman(r) else 'Male', Race=NAMES[f'{int(r[:2]) - woman(r):02}'])


def owner(r, h):
    """Race whose folder holds the materials of hairstyle h worn by race r."""
    if not 100 < h <= 200 or r in ('1501', '1601'): return r       # special to one race
    if h <= 115 and r in ('0701', '0801'): return r
    return '0201' if woman(r) else '0101'


# ---------- change from one race to the other
@lru_cache(1)
def _deformers():
    b = sqpack.read('chara/xls/boneDeformer/human.pbd'); n = struct.unpack_from('<i', b)[0]; heads = [struct.unpack_from('<HhIf', b, 4 + 12 * i) for i in range(n)]; tree = [struct.unpack_from('<4h', b, 4 + 12 * n + 8 * i) for i in range(n)]; r = {}
    for race, i, at, _ in heads:
        bones = {}
        if at:
            k = struct.unpack_from('<i', b, at)[0]; names = struct.unpack_from(f'<{k}H', b, at + 4); q = at + 4 + 2 * k + -(4 + 2 * k) % 4
            for j in range(k): s = at + names[j]; m = np.eye(4); m[:3] = np.frombuffer(b, '<f4', 12, q + 48 * j).reshape(3, 4); bones[b[s:b.index(b'\0', s)].decode()] = m
        p = tree[i][0]; r[f'{race:04}'] = bones, None if p < 0 else next((f'{e[0]:04}' for e in heads if e[1] == p), None)
    return r


@lru_cache(None)
def _from_midlander(bone, race):
    m = np.eye(4)
    while race: bones, parent = _deformers()[race]; m = m @ bones.get(bone, np.eye(4)); race = parent
    return m
def known_bone(b): return b in _deformers()['0201'][0]
def matrix(bone, a, b): return _from_midlander(bone, b) @ np.linalg.inv(_from_midlander(bone, a))


def move(P, W, bones, a, b, otherwise='j_kao'):
    """Points of race a placed on race b as the game does it, and the matrix used at each point. W: weights, one column per name of bones."""
    M = np.stack([matrix(o if known_bone(o) else otherwise, a, b) for o in bones]); s = W.sum(1, keepdims=True); W = np.where(s > 1e-6, W / np.maximum(s, 1e-9), np.eye(len(bones))[0]); L = np.einsum('vb,bij->vij', W, M)
    return np.einsum('vij,vj->vi', L[:, :3, :3], P) + L[:, :3, 3], L[:, :3, :3]


# ---------- skeletons of the hairstyles
@lru_cache(1)
def hair_skeletons():
    """{(race, hairstyle): number of its skeleton}"""
    b = sqpack.read('chara/xls/charadb/hairSkeletonTemplate.est'); n = struct.unpack_from('<I', b)[0]; k = struct.unpack_from(f'<{2 * n}H', b, 4); v = struct.unpack_from(f'<{n}H', b, 4 + 4 * n)
    return {(f'{k[2 * i + 1]:04}', k[2 * i]): v[i] for i in range(n)}


@lru_cache(None)
def skeleton_bones(race, number):
    """Names of the bones of a hair skeleton of the game, or None if this race does not have it."""
    try: b = sqpack.read(f'chara/human/c{race}/skeleton/hair/h{number:04}/skl_c{race}h{number:04}.sklb')
    except (OSError, ValueError, struct.error): return None
    return None if b is None else frozenset(x.decode() for x in re.findall(rb'j_ex_h\d{4}_\w+|j_\w+|n_\w+', b))


def exists(path):
    try: return sqpack.h(path) in sqpack._load_index('04')
    except OSError: return False
@lru_cache(None)
def face_numbers(r): return [f for f in (*range(1, 11), *range(101, 111), *range(201, 206)) if exists(f'chara/human/c{r}/obj/face/f{f:04}/model/c{r}f{f:04}_fac.mdl')]
@lru_cache(None)
def face(r, f):
    """(meshes of the skin, meshes of the irises) of a face of the game."""
    from . import mdl
    ms = [m for m in mdl.read(sqpack.read(f'chara/human/c{r}/obj/face/f{f:04}/model/c{r}f{f:04}_fac.mdl'))[0] if m.vc]; return [m for m in ms if '_fac_a' in m.mat], [m for m in ms if '_iri_' in m.mat]
