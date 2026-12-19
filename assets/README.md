# Rail Baron: Train Empire — 3D Assets Mapping

All 17 `.glb` models and 3 texture atlases are CC0 assets sourced from the Kenney packs in Google Drive folder A (`car`, `nature`, `town`, `train`). Folder B contained only Blend/FBX/OBJ files (no GLB format).

## GLB Models (17 files)

| Game Model Name | Source Pack | Source File | Texture Atlas |
|---|---|---|---|
| `locomotive_steam.glb` | Kenney `train` (`GLB format`) | `train-locomotive-a.glb` | `Textures/colormap_train.png` |
| `locomotive_freight.glb` | Kenney `train` (`GLB format`) | `train-locomotive-b.glb` | `Textures/colormap_train.png` |
| `locomotive_diesel.glb` | Kenney `train` (`GLB format`) | `train-diesel-a.glb` | `Textures/colormap_train.png` |
| `locomotive_electric.glb` | Kenney `train` (`GLB format`) | `train-electric-city-a.glb` | `Textures/colormap_train.png` |
| `locomotive_bullet.glb` | Kenney `train` (`GLB format`) | `train-electric-bullet-a.glb` | `Textures/colormap_train.png` |
| `locomotive_nova.glb` | Kenney `train` (`GLB format`) | `train-electric-double-a.glb` | `Textures/colormap_train.png` |
| `wagon_flat.glb` | Kenney `train` (`GLB format`) | `train-carriage-flatbed.glb` | `Textures/colormap_train.png` |
| `wagon_box.glb` | Kenney `train` (`GLB format`) | `train-carriage-box.glb` | `Textures/colormap_train.png` |
| `wagon_tank.glb` | Kenney `train` (`GLB format`) | `train-carriage-tank.glb` | `Textures/colormap_train.png` |
| `tree.glb` | Kenney `nature` (`GLTF format`) | `tree_default.glb` | Material colors |
| `pine_tree.glb` | Kenney `nature` (`GLTF format`) | `tree_pineDefaultA.glb` | Material colors |
| `bridge.glb` | Kenney `nature` (`GLTF format`) | `bridge_wood.glb` | Material colors |
| `rock.glb` | Kenney `nature` (`GLTF format`) | `rock_largeA.glb` | Material colors |
| `cactus.glb` | Kenney `nature` (`GLTF format`) | `cactus_tall.glb` | Material colors |
| `fence.glb` | Kenney `nature` (`GLTF format`) | `fence_simple.glb` | Material colors |
| `street_lamp.glb` | Kenney `town` (`GLB format`) | `lantern.glb` | `Textures/colormap_town.png` |
| `car.glb` | Kenney `car` (`GLB format`) | `sedan.glb` | `Textures/colormap_car.png` |

## Texture Atlases (`/assets/Textures/`)

- `colormap_train.png` — Kenney `train/Models/GLB format/Textures/colormap.png`
- `colormap_town.png` — Kenney `town/Models/GLB format/Textures/colormap.png`
- `colormap_car.png` — Kenney `car/Models/GLB format/Textures/colormap.png`

Each GLB image URI referencing `Textures/colormap.png` was patched to point directly to its corresponding atlas file above (loaded with `flipY = false`).

## Colored Box Fallbacks (4 slots)

These 4 slots intentionally stay as stylized colored box fallbacks inside `index.html`:
- `station_desert`
- `station_city`
- `house`
- `horse`
