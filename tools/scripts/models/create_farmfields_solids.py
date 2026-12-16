"""Build opaque photo-textured Farmlands meshes in a separate staging directory."""

import argparse
import io
import json
import math
import random
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter
from skimage.measure import marching_cubes


ROOT = Path(__file__).resolve().parents[3]
PHOTOS = ROOT / 'content/models/textures'
PIECES = {
    # Photograph, in-world width (None keeps the photograph's aspect), height, maximum half-depth.
    'fence-run': ('fence-side-v01', 5.196, 1.5, 0.095),
    'stonewall-run': ('stonewall-side-v01', 5.196, 1.1, 0.29),
    'hedge-run': ('hedge-side-v01', 5.196, 1.9, 0.41),
    'sheaves': ('sheaves-v01', None, 1.9, 0.44),
    'scarecrow-grim': ('scarecrow-v02', None, 2.9, 0.23),
    'haystack': ('haystack-v01', None, 3.2, 1.28),
}
PLANTS = {
    'wheat-field': ('wheat-side-v01', 7, 5, 1.25, 'wheat'),
    'pasture-field': ('grass-side-v01', 7, 5, 0.46, 'grass'),
    'pasture-plot': ('grass-side-v01', 3, 3, 0.46, 'grass'),
    'pasture-row': ('grass-side-v01', 3, 1, 0.46, 'grass'),
    'tallgrass-field': ('tallgrass-side-v01', 7, 5, 1.05, 'tall'),
    'tallgrass-plot': ('tallgrass-side-v01', 3, 3, 1.05, 'tall'),
    'tallgrass-row': ('tallgrass-side-v01', 3, 1, 1.05, 'tall'),
    'vegetable-row': ('vegetable-side-v01', 3, 1, 0.55, 'vegetable'),
    'wildflowers-plot': ('wildflowers-side-v01', 3, 3, 0.5, 'flowers'),
}
WAYPOINTS = {'road-passage', 'road-exit'}


def photograph(stem):
    with Image.open(PHOTOS / f'farmfields-{stem}.png') as source:
        image = source.convert('RGBA')
    shape = image.getchannel('A').point(lambda value: 255 if value >= 102 else 0)
    return image.crop(shape.getbbox())


def profile_mesh(image, width, height, depth, key):
    # Inside each silhouette row, taper the depth toward the outer edge.
    # The distance transform preserves holes between rails, sleeves and stems.
    nx, nz = round(width * 48), round(height * 48)
    alpha = np.asarray(image.resize((nx, nz), Image.Resampling.LANCZOS))[:, :, 3][::-1]
    inside = alpha >= 102
    distance = distance_transform_edt(inside, sampling=(height / nz, width / nx))
    if key in ('fence-run', 'stonewall-run', 'hedge-run'):
        depth_map = np.minimum(depth, 0.046 + 1.85 * distance)
        if key != 'fence-run':
            z, x = np.indices(inside.shape)
            depth_map *= 1 + 0.11 * np.sin(x * 0.22 + z * 0.35) * np.cos(z * 0.27 - x * 0.09)
    elif key == 'haystack':
        columns = np.arange(nx)
        depth_map = np.zeros_like(distance)
        for iz, row in enumerate(inside):
            xs = np.flatnonzero(row)
            if xs.size:
                radius = max((xs[-1] - xs[0] + 1) / 2, 1)
                center = (xs[-1] + xs[0]) / 2
                section = np.sqrt(np.maximum(0, 1 - ((columns - center) / radius) ** 2))
                depth_map[iz] = section * min(depth, radius * width / nx)
    else:
        depth_map = np.minimum(depth, 0.019 + 1.05 * np.sqrt(distance * depth) + 0.37 * distance)
    sample = min(width / nx, height / nz)
    dy = np.arange(-math.ceil(depth / sample) - 2, math.ceil(depth / sample) + 3) * sample
    solid = inside[:, :, None] & (np.abs(dy)[None, None, :] <= depth_map[:, :, None])
    if key == 'haystack':
        solid = gaussian_filter(solid.astype(np.float32), 0.85) > 0.48
    verts, faces, _, _ = marching_cubes(
        np.pad(solid, ((1, 1), (1, 1), (0, 0))), 0.5, gradient_direction='descent')
    z, x, y = verts.T
    position = np.column_stack(((x - 0.5) * width / nx - width / 2, (z - 0.5) * height / nz, -(y + dy[0] / sample) * sample))
    uv = np.column_stack((np.clip((x - 0.5) / nx, 0, 1), np.clip(1 - (z - 0.5) / nz, 0, 1)))
    return map_surfaces(position, faces, uv, key)


def map_surfaces(positions, faces, uv, key):
    """Give side faces their own projection so photographed detail has usable width."""
    triangles = positions[faces]
    normals = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-10)
    if np.einsum('ij,ij->i', triangles[:, 0], normals).sum() < 0:
        normals = -normals
    direction = np.argmax(np.abs(normals), axis=1)
    groups = np.where(direction == 2, np.where(normals[:, 2] > 0, 0, 3), direction + 1)
    output_positions, output_faces, output_uv = [], [], []
    offset = 0
    for group in range(4):
        selected = faces[groups == group]
        if not selected.size:
            continue
        indices, local = np.unique(selected.ravel(), return_inverse=True)
        xyz = positions[indices]
        coords = uv[indices].copy()
        x, z, depth = xyz.T
        if key == 'haystack':
            azimuth = np.arctan2(x, depth)
            coords[:, 0] = 0.5 + 0.28 * np.sin(2 * azimuth)
        elif group == 1:
            coords[:, 0] = 0.38 + 0.24 * np.sin(depth * 12 + x * 0.7)
        elif group == 2:
            coords[:, 1] = 0.28 + 0.18 * np.sin(depth * 9)
        if key == 'scarecrow-grim' and group != 0:
            # Sample unmarked cloth for the back of the head, below the straw hat.
            head = (coords[:, 1] >= 0.12) & (coords[:, 1] <= 0.29) & (np.abs(x) < 0.42)
            coords[head, 0] = 0.47 + 0.06 * np.sin(depth[head] * 14)
            coords[head, 1] = 0.31 + 0.09 * (coords[head, 1] - 0.12)
        output_positions.append(xyz)
        output_faces.append(local.reshape(-1, 3) + offset)
        output_uv.append(coords)
        offset += len(indices)
    return np.concatenate(output_positions), np.concatenate(output_faces), np.concatenate(output_uv)


def planted_mesh(image, cols, rows, height, kind):
    """Curved, closed blades, broad leaves and seed heads. Every part has thickness."""
    rng = random.Random(371 + cols + rows)
    vertices, faces, uv = [], [], []
    pixels = np.asarray(image) / 255
    red = (pixels[:, :, 0] > 1.55 * pixels[:, :, 1]) & (pixels[:, :, 3] > 0.8)
    bloom = np.argwhere(red)
    bloom_uv = (0.38, 0.45)
    if bloom.size:
        by, bx = bloom[len(bloom) // 2]
        bloom_uv = ((bx + 0.5) / image.width, (by + 0.5) / image.height)

    def leaf(x, y, base, angle, rise, spread, width, thick, style='leaf'):
        cos, sin = math.cos(angle), math.sin(angle)
        front = len(vertices)
        if style == 'seed':
            widths, levels, spread_power = (0.08, 1.0, 0.72, 0.08), (0.0, 0.22, 0.73, 1.0), 1.35
            u0, v0, v1 = (rng.uniform(0.1, 0.9), 0.05, 0.37)
        elif style == 'petal':
            widths, levels, spread_power = (0.10, 0.75, 1.0, 0.18), (0.0, 0.32, 0.72, 1.0), 1.0
            u0, v0, v1 = (*bloom_uv, bloom_uv[1])
        else:
            widths, levels, spread_power = (0.42, 1.0, 0.65, 0.025), (0.0, 0.24, 0.63, 1.0), 1.8
            u0, v0, v1 = (rng.uniform(0.1, 0.9), 0.97, 0.43)
        for t, section in zip(levels, widths):
            bend = spread * t**spread_power
            z = base + rise * t + (spread * 0.12 * math.sin(t * math.pi) if style == 'petal' else 0)
            for lateral, depth in ((1, 0), (0, 1), (-1, 0), (0, -1)):
                px = x + cos * (bend + depth * thick * section) - sin * lateral * width * section
                py = y + sin * (bend + depth * thick * section) + cos * lateral * width * section
                vertices.append((px, z, -py))
                uv.append((u0 + lateral * 0.009 if style != 'petal' else u0, v0 + t * (v1 - v0)))
        faces.extend(((front, front + 1, front + 2), (front, front + 2, front + 3)))
        for ring in range(3):
            a = front + ring * 4
            for j in range(4):
                k = (j + 1) % 4
                faces.extend(((a + j, a + j + 4, a + k + 4), (a + j, a + k + 4, a + k)))
        last = front + 12
        faces.extend(((last, last + 2, last + 1), (last, last + 3, last + 2)))

    def cupped_leaf(x, y, angle, length, width, base, lift, curl, patch):
        start = len(vertices)
        along, across = 14, 10
        plane = (along + 1) * (across + 1)
        direction, transverse = (math.cos(angle), math.sin(angle)), (-math.sin(angle), math.cos(angle))
        for layer in (-1, 1):
            for i in range(along + 1):
                t = i / along
                envelope = 0.025 + math.sin(math.pi * t**1.08)**0.66
                for j in range(across + 1):
                    r = 2 * j / across - 1
                    edge = abs(r)
                    ripple = math.sin(t * 37 + r * 8 + angle) * 0.0045 * edge**1.6 * envelope
                    rad = length * (0.92 * t - curl * t**4)
                    cross = r * width * envelope * (1 + 0.05 * math.cos(t * 33 + r * 4))
                    z = (base + lift * math.sin(t * math.pi / 2)
                         + edge**2 * width * 0.31 * envelope + ripple + layer * 0.003)
                    vertices.append((x + direction[0] * rad + transverse[0] * cross, z,
                                     -(y + direction[1] * rad + transverse[1] * cross)))
                    uv.append((patch[0] + r * patch[2], patch[1] + t * patch[3]))
        stride = across + 1
        for i in range(along):
            for j in range(across):
                a = start + i * stride + j
                b = a + stride
                faces.extend(((a, b + 1, b), (a, a + 1, b + 1),
                              (a + plane, b + plane, b + 1 + plane), (a + plane, b + 1 + plane, a + 1 + plane)))
        sides = [list(range(across + 1)), [i * stride + across for i in range(along + 1)],
                 list(range(plane - 1, along * stride - 1, -1)), [i * stride for i in range(along, -1, -1)]]
        for edge in sides:
            for a, b in zip(edge, edge[1:]):
                a, b = a + start, b + start
                faces.extend(((a, b + plane, a + plane), (a, b, b + plane)))

    w, d = cols * math.sqrt(3), rows * 1.5
    if kind == 'vegetable':
        for row in (-0.23, 0.23):
            for i in range(8):
                x = -w / 2 + (i + 0.5) * w / 8 + rng.uniform(-0.06, 0.06)
                y = row + rng.uniform(-0.045, 0.045)
                phase = rng.uniform(0, math.tau)
                if row < 0 or i % 3 == 0:
                    for layer, (n, length, width, base, lift, curl) in enumerate((
                        (7, 0.35, 0.122, 0.01, 0.10, 0.035),
                        (6, 0.29, 0.106, 0.028, 0.18, 0.10),
                        (5, 0.22, 0.079, 0.059, 0.235, 0.28),
                        (4, 0.17, 0.065, 0.104, 0.236, 0.54),
                    )):
                        for j in range(n):
                            a = phase + layer * 0.53 + j * math.tau / n + rng.uniform(-0.14, 0.14)
                            patch = (0.167 + rng.uniform(-0.011, 0.011), 0.97, 0.022, -0.23)
                            cupped_leaf(x, y, a, length * rng.uniform(0.87, 1.08), width, base, lift, curl, patch)
                else:
                    patch = (0.136, 0.72, 0.013, -0.31) if i % 2 else (0.058, 0.46, 0.01, -0.38)
                    for j in range(8):
                        a = phase + j * 2.39996
                        cupped_leaf(x, y, a, rng.uniform(0.13, 0.25), rng.uniform(0.027, 0.061),
                                    0.014, rng.uniform(0.27, 0.45), 0.03, patch)
    else:
        spacing = (0.30, 0.38) if kind == 'wheat' else (0.36, 0.37)
        nx, ny = round(w / spacing[0]), max(1, round(d / spacing[1]))
        for iy in range(ny):
            for ix in range(nx):
                x = -w / 2 + (ix + rng.uniform(0.3, 0.7)) * w / nx
                y = -d / 2 + (iy + rng.uniform(0.3, 0.7)) * d / ny
                for _ in range(3 if kind == 'wheat' else 4):
                    a = rng.random() * 2 * math.pi
                    h = height * rng.uniform(0.36, 0.96)
                    s = rng.uniform(0.035, 0.125) if kind == 'wheat' else rng.uniform(0.10, 0.23)
                    leaf(x, y, 0, a, h, s, 0.014 if kind == 'wheat' else 0.041, 0.003)
                    if kind == 'wheat' or (kind == 'tall' and rng.random() < 0.27):
                        head = height * rng.uniform(0.09, 0.16)
                        leaf(x + math.cos(a) * s, y + math.sin(a) * s, h, a, head, 0.04, 0.028, 0.022, 'seed')
                    if kind == 'wheat':
                        leaf(x, y, h * 0.43, a + 2, h * 0.24, 0.15, 0.025, 0.004)
                if kind == 'flowers' and rng.random() < 0.57:
                    h = height * rng.uniform(0.57, 0.94)
                    leaf(x, y, 0, 0, h, 0.0, 0.006, 0.004)
                    for j in range(5):
                        leaf(x, y, h - 0.012, j * 2 * math.pi / 5, 0.021, 0.066, 0.023, 0.004, 'petal')
    return np.asarray(vertices), np.asarray(faces), np.asarray(uv)


def opaque_albedo(image):
    # Fill the transparent guard band with the nearest photographed foreground
    # so edge texels remain clean when the engine downsamples the texture.
    rgba = np.asarray(image)
    gap = rgba[:, :, 3] < 102
    nearest = distance_transform_edt(gap, return_distances=False, return_indices=True)
    rgb = rgba[nearest[0], nearest[1], :3]
    buffer = io.BytesIO()
    Image.fromarray(rgb).save(buffer, 'JPEG', quality=95, subsampling=0)
    return buffer.getvalue()


def on_cultivated_soil(image, positions, faces, uv, key):
    """Build low ridges with the project's photographed soil underneath planted rows."""
    _, cols, rows, _, _ = PLANTS[key]
    width, depth = cols * math.sqrt(3), rows * 1.5
    soil = Image.open(PHOTOS / 'farmlands-tilled-soil-v01.jpg').convert('RGBA')
    tile = 1024
    atlas = Image.new('RGBA', (tile * 2, tile))
    atlas.paste(image.resize((tile, tile), Image.Resampling.LANCZOS), (0, 0))
    atlas.paste(soil.resize((tile, tile), Image.Resampling.LANCZOS), (tile, 0))
    uv = uv.copy()
    uv[:, 0] *= 0.499
    xs = np.linspace(-width / 2, width / 2, round(width * 8) + 1)
    ys = np.linspace(-depth / 2, depth / 2, round(depth * 14) + 1)
    nodes, indices, texture = [], [], []
    for iy, y in enumerate(ys):
        for ix, x in enumerate(xs):
            t = (x + width / 2) / width
            s = (y + depth / 2) / depth
            edge = min(1, ix * 0.35, iy * 0.35, (len(xs) - ix - 1) * 0.35, (len(ys) - iy - 1) * 0.35)
            rows_per_bed = 2 if key == 'vegetable-row' else round(depth / 0.39)
            relief = edge * (0.016 + (0.5 + 0.5 * math.cos(math.tau * s * rows_per_bed)) * 0.085)
            relief += edge * math.sin(x * 17 + y * 23) * 0.007
            nodes.append((x, max(0.007, relief), -y))
            texture.append((0.501 + t * 0.498, 1 - s))
            if ix and iy:
                a = iy * len(xs) + ix
                indices.extend(((a, a - 1, a - 1 - len(xs)), (a, a - 1 - len(xs), a - len(xs))))
    positions = positions.copy()
    positions[:, 1] += 0.07
    return atlas, np.vstack((positions, nodes)), np.vstack((faces, np.asarray(indices) + len(positions))), np.vstack((uv, texture))


def standing_stone(key):
    """Weathered roadside waystone with a recessed waist and an eroded face."""
    vertices, uv, faces = [], [], []
    levels = (0, 0.08, 0.25, 0.71, 0.91, 1)
    widths = (1.02, 1.02, 0.78, 0.84, 0.68, 0.21)
    segments = 16
    height = 0.94 if key == 'road-passage' else 1.22
    for j, (level, width) in enumerate(zip(levels, widths)):
        for i in range(segments):
            angle = i * math.tau / segments
            uneven = 1 + 0.08 * math.cos(5 * angle + j * 0.35)
            x = math.cos(angle) * width * uneven * 0.41
            y = math.sin(angle) * width * uneven * 0.32
            z = level * height + 0.025 * level * math.cos(3 * angle + j)
            vertices.append((x, z, y))
            uv.append((0.48 + 0.32 * (math.cos(angle) if abs(x) < 0.28 else math.sin(angle)), 0.94 - level * 0.65))
    for j in range(len(levels) - 1):
        for i in range(segments):
            a, b = j * segments + i, j * segments + (i + 1) % segments
            faces.extend(((a, b, b + segments), (a, b + segments, a + segments)))
    top = (len(levels) - 1) * segments
    for i in range(1, segments - 1):
        faces.extend(((0, i + 1, i), (top, top + i, top + i + 1)))
    return np.asarray(vertices), np.asarray(faces), np.asarray(uv)


def timber_fence(image):
    """Three independent split rails and four shaped, weathered wooden posts."""
    width, height = 5.196, 1.5
    alpha = np.asarray(image.getchannel('A'))
    points, faces, uv = [], [], []
    rng = random.Random(250)

    def runs(mask):
        return np.flatnonzero(np.diff(np.r_[False, mask, False])).reshape(-1, 2)

    def timber(start, end, span, along_post):
        first = len(points)
        bevel = 0.18
        ring = ((-1 + bevel, -1), (1 - bevel, -1), (1, -1 + bevel), (1, 1 - bevel),
                (1 - bevel, 1), (-1 + bevel, 1), (-1, 1 - bevel), (-1, -1 + bevel))
        sections = 24 if not along_post else 12
        phase = rng.random() * math.tau
        for j in range(sections + 1):
            t = j / sections
            length = start + (end - start) * t
            centre = sum(span) / 2
            waviness = math.sin(t * 18 + phase) * (0.0025 if along_post else 0.006)
            cross_width = (span[1] - span[0]) * 0.5 * (1 + 0.10 * math.sin(t * 29 + phase))
            for cross, depth in ring:
                front = depth * (0.078 if along_post else 0.044)
                side = centre + waviness + cross * cross_width
                if along_post:
                    x, y = side, length + (0.023 * cross if j == sections else 0)
                else:
                    x, y = length, side
                points.append((x, y, front + 0.004 * math.sin(t * 26 + cross)))
                # Keep the UV inside the photographed timber, including on the chamfer.
                if along_post:
                    u = (centre + cross * cross_width * 0.72) / width + 0.5
                    v = 1 - min(0.98, max(0.08, length / height))
                else:
                    u = min(0.999, max(0.001, x / width + 0.5))
                    v = 1 - (centre + 0.75 * cross * cross_width) / height
                uv.append((u, v))
            if j:
                a, b = first + (j - 1) * 8, first + j * 8
                for i in range(8):
                    k = (i + 1) % 8
                    faces.extend(((a + i, b + k, a + k), (a + i, b + i, b + k)) if along_post else
                                 ((a + i, a + k, b + k), (a + i, b + k, b + i)))
        end_ring = first + sections * 8
        for i in range(1, 7):
            faces.extend(((first, first + i, first + i + 1), (end_ring, end_ring + i + 1, end_ring + i))
                         if along_post else
                         ((first, first + i + 1, first + i), (end_ring, end_ring + i, end_ring + i + 1)))

    rails = runs(alpha[:, 0] > 102)
    posts = runs(alpha[-2, :] > 102)
    rails = [(a, b) for a, b in rails if b - a > 10]
    posts = [(a, b) for a, b in posts if b - a > 10]
    if len(rails) != 3 or len(posts) != 4:
        raise ValueError(f'Fence photo must have three rails and four posts, found {len(rails)} and {len(posts)}')
    for a, b in rails:
        timber(-width / 2, width / 2, (height * (1 - b / image.height), height * (1 - a / image.height)), False)
    for a, b in posts:
        timber(0, rng.uniform(height - 0.04, height), (width * (a / image.width - 0.5), width * (b / image.width - 0.5)), True)
    return np.asarray(points), np.asarray(faces), np.asarray(uv)


def wheat_bundle():
    """Three tied sheaves with individual curved stems, kernels and wrapped cord."""
    points, faces, uv = [], [], []
    rng = random.Random(584)

    def sweep(centres, sizes, u, v_range, sides):
        start = len(points)
        for ring, ((x, z, y), radius) in enumerate(zip(centres, sizes)):
            t = ring / (len(centres) - 1)
            for n in range(sides):
                a = math.tau * n / sides
                points.append((x + math.cos(a) * radius, z, y + math.sin(a) * radius))
                uv.append(((u + 0.014 * math.cos(a)) % 1, v_range[0] + t * (v_range[1] - v_range[0])))
        for n in range(1, sides - 1):
            last = start + sides * (len(centres) - 1)
            faces.extend(((start, start + n + 1, start + n), (last, last + n, last + n + 1)))
        for ring in range(len(centres) - 1):
            for n in range(sides):
                a = start + ring * sides + n
                b = start + ring * sides + (n + 1) % sides
                faces.extend(((a, b, b + sides), (a, b + sides, a + sides)))

    for idx, (cx, cy, h, lean_x, lean_y) in enumerate((
        (-0.30, 0.04, 1.73, -0.12, 0.04),
        (0.30, 0.02, 1.67, 0.14, 0.04),
        (0.0, 0.25, 1.90, 0.015, 0.12),
    )):
        tie_z = h * 0.42
        for i in range(143):
            a = i * 2.39996 + rng.uniform(-0.15, 0.15)
            r = math.sqrt((i + 0.5) / 143)
            dx, dy = math.cos(a) * r, math.sin(a) * r
            stalk = h * rng.uniform(0.78, 0.94)
            profile = ((0, 0.23), (tie_z, 0.113), (h * 0.66, 0.16), (stalk, 0.24))
            centres = [(cx + lean_x * z / h + dx * w, z, cy + lean_y * z / h + dy * w) for z, w in profile]
            u = (0.15 + idx * 0.25 + rng.uniform(-0.11, 0.11)) % 1
            sweep(centres, (0.0068, 0.006, 0.0048, 0.0035), u, (0.97, 0.74), 8)
            x, z, y = centres[-1]
            ear = min(h - z, rng.uniform(0.11, 0.19))
            for j in range(6):
                az = a + j * math.pi * 0.81
                k = j / 5
                gap = (0.011 + rng.random() * 0.002) * (1 - k * 0.5)
                ex, ey = x + math.cos(az) * gap, y + math.sin(az) * gap
                ez = z + ear * (0.05 + 0.83 * k)
                sweep(((ex, ez - 0.019, ey), (ex, ez, ey), (ex, ez + 0.024, ey)),
                      (0.002, 0.0118 * (1 - k * 0.44), 0.001), u, (0.14, 0.33), 8)
        tx, ty = cx + lean_x * tie_z / h, cy + lean_y * tie_z / h
        for turn in range(3):
            z0 = tie_z - 0.019 + turn * 0.014
            for i in range(72):
                a0, a1 = math.tau * i / 72, math.tau * (i + 1) / 72
                a0 += turn * 0.15
                a1 += turn * 0.15
                start = len(points)
                for a in (a0, a1):
                    for k in range(6):
                        b = math.tau * k / 6
                        radius = 0.117 + 0.008 * math.cos(b)
                        points.append((tx + radius * math.cos(a), z0 + 0.008 * math.sin(b), ty + radius * math.sin(a)))
                        uv.append((0.49 + 0.042 * math.sin(13 * a + b), 0.55 + 0.015 * math.cos(b)))
                for k in range(6):
                    n = (k + 1) % 6
                    faces.extend(((start + k, start + n, start + n + 6), (start + k, start + n + 6, start + k + 6)))
    return np.asarray(points), np.asarray(faces), np.asarray(uv)


def write_mesh(path, positions, triangles, uv, albedo):
    positions = positions.astype('<f4')
    triangles = triangles.astype('<u4')
    uv = uv.astype('<f4')
    tri = positions[triangles]
    distinct, index = np.unique(positions, axis=0, return_inverse=True)
    normals = np.zeros_like(distinct)
    cross = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    # A closed solid must face out. Flip the winding if its signed volume is negative.
    volume = np.einsum('ij,ij->i', tri[:, 0], cross).sum() / 6
    if volume < 0:
        triangles = triangles[:, [0, 2, 1]]
        cross = -cross
        volume = -volume
    if volume <= 0.00001:
        raise ValueError(f'Mesh has no volume: {path.name}')
    for i in range(3):
        np.add.at(normals, index[triangles[:, i]], cross)
    normals /= np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-10)
    normals = normals[index]

    binary = bytearray()
    views = []
    for data, target in ((positions.tobytes(), 34962), (normals.tobytes(), 34962), (uv.tobytes(), 34962),
                         (triangles.tobytes(), 34963), (albedo, None)):
        view = dict(buffer=0, byteOffset=len(binary), byteLength=len(data))
        if target:
            view['target'] = target
        views.append(view)
        binary.extend(data)
        binary.extend(bytes(-len(binary) % 4))

    def accessor(view, components, count, scalar=5126):
        return dict(bufferView=view, componentType=scalar, count=count, type=components)

    vertex = accessor(0, 'VEC3', len(positions))
    vertex.update(min=positions.min(axis=0).tolist(), max=positions.max(axis=0).tolist())
    gltf = dict(
        asset={'version': '2.0'}, scene=0, scenes=[{'nodes': [0]}], nodes=[{'mesh': 0, 'name': path.stem}],
        meshes=[{'primitives': [{'attributes': {'POSITION': 0, 'NORMAL': 1, 'TEXCOORD_0': 2},
                                 'indices': 3, 'material': 0}]}],
        materials=[{'pbrMetallicRoughness': {'baseColorTexture': {'index': 0}, 'metallicFactor': 0, 'roughnessFactor': 0.92}}],
        textures=[{'source': 0}], images=[{'bufferView': 4, 'mimeType': 'image/jpeg'}],
        accessors=[vertex, accessor(1, 'VEC3', len(positions)), accessor(2, 'VEC2', len(uv)),
                   accessor(3, 'SCALAR', triangles.size, 5125)],
        bufferViews=views, buffers=[{'byteLength': len(binary)}])
    document = json.dumps(gltf, separators=(',', ':')).encode('utf-8')
    document += b' ' * (-len(document) % 4)
    with path.open('xb') as output:
        output.write(struct.pack('<4sII', b'glTF', 2, 28 + len(document) + len(binary)))
        output.write(struct.pack('<I4s', len(document), b'JSON') + document)
        output.write(struct.pack('<I4s', len(binary), b'BIN\0') + binary)
    print(f'{path.name}: {len(triangles)} triangles, {volume:.3f} cubic units', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('pieces', nargs='*', metavar='PIECE')
    args = parser.parse_args()
    keys = args.pieces or [*PIECES, *PLANTS, *sorted(WAYPOINTS)]
    for key in keys:
        if key not in PIECES and key not in PLANTS and key not in WAYPOINTS:
            parser.error(f'unknown piece {key}')
    sys.path.insert(0, str(ROOT / 'tools/scripts/sprites'))
    import heavy_turn
    heavy_turn.enter('Farmlands: malhas 3D sólidas de construção e vegetação')
    args.output.mkdir(parents=True, exist_ok=True)
    for key in keys:
        if key == 'fence-run':
            source = photograph(PIECES[key][0])
            positions, faces, uv = timber_fence(source)
        elif key == 'sheaves':
            source = photograph(PIECES[key][0])
            positions, faces, uv = wheat_bundle()
        elif key in PIECES:
            stem, width, height, depth = PIECES[key]
            source = photograph(stem)
            resolved_width = width or height * source.width / source.height
            positions, faces, uv = profile_mesh(source, resolved_width, height, depth, key)
        elif key in PLANTS:
            stem, cols, rows, height, kind = PLANTS[key]
            source = photograph(stem)
            positions, faces, uv = planted_mesh(source, cols, rows, height, kind)
            if key in ('vegetable-row', 'wheat-field'):
                source, positions, faces, uv = on_cultivated_soil(source, positions, faces, uv, key)
        else:
            source = photograph('stonewall-side-v01')
            positions, faces, uv = standing_stone(key)
        write_mesh(args.output / f'{key}-solid-v01.glb', positions, faces, uv, opaque_albedo(source))


if __name__ == '__main__':
    main()
