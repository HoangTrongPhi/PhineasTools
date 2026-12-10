# AI Asset Prep (Unreal) — Blender add-on

Đưa asset sinh bằng AI (Meshy, Tripo, Hunyuan, Rodin...) về chuẩn Unreal Engine.
Bổ sung cho **Blender_ValidationTool** (Validation lo kiểm tra + "Prepare for Unreal";
add-on này lo các bước sinh dữ liệu mới: LOD, collision, lightmap UV, ORM, batch).

## Cài đặt
1. Nén thư mục `Blender_AIAssetPrep` thành `Blender_AIAssetPrep.zip`.
2. Blender > Edit > Preferences > Add-ons > (mũi tên ▾) Install from Disk… > chọn file zip.
3. Bật "AI Asset Prep (Unreal)". Panel nằm ở View3D > Sidebar (N) > tab **AI Asset Prep**.

Đã test với Blender 5.1 (bpy). Code chỉ dùng API có từ Blender 4.0.

## Các bước (panel)
| Nút | Việc làm |
|---|---|
| Import AI Assets | Import GLB/glTF/FBX/OBJ, gộp mesh, bỏ empty, đặt tên `SM_<Tên>`, normalize |
| Normalize | Apply transform, scale theo "Chiều cao (m)", pivot về đáy-giữa |
| Cleanup Mesh | Merge vertex trùng, xoá geometry rời, mặt diện tích 0, mảnh nhỏ bay lơ lửng, tính lại normal |
| Decimate to Budget | Giảm tris về budget của preset |
| Lightmap UV | Tạo UV kênh 2 `LightmapUV` (Lightmap Pack, margin theo độ phân giải) |
| Generate LODs | Tạo `SM_X_LOD1..N`, gom dưới Empty `LodGroup` → Unreal nhận thành LOD |
| Generate UCX Collision | `UCX_SM_X_00` convex hull (≤ 64 vertex) hoặc box |
| Textures → Unreal | `T_X_BaseColor`, `T_X_Normal` (lật G sang DirectX), `T_X_ORM` (R=AO, G=Roughness, B=Metallic), resize lũy thừa của 2 |
| Run All + Export | Tất cả các bước + xuất `SM_X.fbx` và `Textures/` vào thư mục xuất |

Preset (`Config.py`): `prop_small`, `prop_large`, `hero`, `nanite` (giữ high-poly, không LOD, không lightmap).

## Batch cả thư mục (không mở giao diện)
```
blender -b --factory-startup --python Blender_AIAssetPrep/batch.py -- ^
    --input D:/AI_Assets/raw --output D:/AI_Assets/unreal --preset prop_small --height 1.0
```
Kết quả: `<output>/SM_<Tên>/SM_<Tên>.fbx`, `Textures/`, và `<output>/report.json` (số tris trước/sau,
LOD, collision, texture, lỗi nếu có). `--preset-file my.json` để ghi đè giá trị preset.

## Import vào Unreal
- Kéo FBX vào Content Browser. Collision `UCX_` và LOD group được nhận tự động.
- Texture `_Normal` và `_ORM`: tắt sRGB (ORM dùng compression Masks, Normal dùng Normalmap).
- Preset `nanite`: bật Nanite khi import.

## Test
```
pip install bpy pytest
python -m pytest Blender_AIAssetPrep/tests
```
