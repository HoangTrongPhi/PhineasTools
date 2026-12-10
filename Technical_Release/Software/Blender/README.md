# PhineasTools Validation (Blender)

Add-on Blender kiểm tra lỗi mesh và chuẩn bị asset (kể cả asset sinh bằng AI như Meshy, Tripo) để đưa vào **Unreal Engine**.

Hỗ trợ Blender **4.2 LTS trở lên** (đã test trên 4.2 LTS và 5.3).

## Cài đặt

1. Lấy file `PhineasTools_Validation-<version>.zip`, hoặc tự đóng gói:
   ```
   python Technical_Release/Software/Blender/build_addon.py
   ```
   File zip sẽ nằm ở `Technical_Release/Software/Blender/dist/`.
2. Mở Blender, vào **Edit > Preferences > Get Extensions**, bấm nút **˅** ở góc trên bên phải và chọn **Install from Disk...**, rồi chọn file `.zip`. Cách khác là kéo thả file `.zip` vào cửa sổ Blender.
3. Trong 3D Viewport bấm **N**, sau đó mở tab **Validation Tools**.

Khi cài bản mới, bạn chỉ cần Install from Disk lại và Blender sẽ tự ghi đè bản cũ.

## Sửa code trực tiếp (dành cho dev)

Dùng `Mirror_To_Blender.bat` nằm cùng thư mục với README này. File sẽ tự tìm mọi version Blender trong `%APPDATA%\Blender Foundation\Blender\` và đưa code vào `extensions\user_default\phineastools_validation`.

- `Mirror_To_Blender.bat link` (**khuyên dùng khi sửa code**): tạo junction để Blender đọc thẳng code trong repo. Sửa file xong, trong Blender mở **Validation Tools > Settings > Reload Add-on Code** là code mới được nạp, không cần chạy lại file `.bat`.
- `Mirror_To_Blender.bat` (không tham số): copy bằng `robocopy /MIR` giống `Install_PhineasTools.bat`. Mỗi lần sửa code cần chạy lại file này rồi bấm **Reload Add-on Code**.

Lần đầu, vào **Edit > Preferences > Add-ons** và bật **PhineasTools Validation**. Lệnh F3 > Reload Scripts của Blender không nạp lại các file trong `Model/` và `Controller/`, nên hãy dùng nút **Reload Add-on Code**.

## Quy trình cho asset AI vào Unreal

1. Import file GLB hoặc FBX từ Meshy/Tripo rồi chọn mesh.
2. Bấm **Unreal AI Preset** để bật đúng các check cần cho Unreal (Concave và Lamina sẽ được tắt, vì asset AI luôn là tam giác).
3. Bấm **Run All**. Mỗi check sẽ hiện OK hoặc lỗi. Chi tiết nằm trong Text Editor, mục `Validation_Report`.
4. Bấm ▶ ở từng dòng để xem chỗ lỗi. Tool sẽ vào Edit Mode và chọn sẵn vertex, edge hoặc face bị lỗi.
5. Mở **Unreal Export** và bấm **Prepare for Unreal** để tự sửa các lỗi phổ biến. Bước này có thể hoàn tác bằng Ctrl+Z.
   - Apply modifier, Merge by Distance, xoá geometry rời, dissolve face suy biến
   - Recalculate normals ra ngoài, apply rotation và scale
   - Đưa pivot về đáy-giữa và đặt object về world origin
   - Xoá material slot không dùng, đổi tên theo chuẩn `SM_` / `M_` / `T_<name>_BC|N|ORM`. Bạn nên nhập **Asset Name** (ví dụ `Chair`), vì tên do AI đặt như `Mesh_0` không có nghĩa.
6. Chạy lại **Run All**. Những lỗi còn lại cần xử lý tay: triangle budget (decimate hoặc retopo), kích thước texture, overlap UV, tỉ lệ thật.
7. Chọn **Export Folder** rồi bấm **Export FBX for Unreal**. Tool xuất mỗi mesh thành một file `SM_<name>.fbx`, còn texture PNG nằm trong `Textures/`. Normal map được lật kênh G (OpenGL sang DirectX) nếu bạn bật tuỳ chọn đó.

## Chạy headless (batch, Poseidon)

`headless_validate.py` chạy các check trên một file mà không mở giao diện Blender, và ghi kết quả ra JSON:
```
blender -b --factory-startup --python Blender_ValidationTool/headless_validate.py -- ^
    --input D:/AI_Assets/SM_Chair.fbx --report D:/AI_Assets/SM_Chair.validation.json ^
    --checks unreal_ai --set tri_budget=20000 --strict
```
- `--input`: `.fbx`, `.glb`, `.gltf`, `.obj` hoặc `.blend`. File gốc không bị sửa.
- `--checks`: `unreal_ai` (mặc định, giống nút Unreal AI Preset), `all`, hoặc danh sách key như `geo_budget,uv_missing`.
- `--set KEY=VALUE`: ghi đè ngưỡng trong Settings (`tri_budget`, `max_uv_sets`, `max_tex_size`, `min_size_m`, `max_size_m`, các prefix).
- Exit code: 0 khi chạy xong, 1 khi có lỗi asset và bật `--strict`, 2 khi không đọc được file hoặc sai tham số.
- stdout có dòng `PP_PROGRESS` (tiến độ) và `PP_PROBLEM` (mỗi lỗi một dòng) để Poseidon đọc. Trong Poseidon, dùng bước recipe `blenderScript` với `"args": ["--input", "{file}", "--report", "{report}"]`.

## Danh sách check

| Nhóm | Check | Ý nghĩa |
|---|---|---|
| Geometry | Concave Faces, Lamina Faces | n-gon lõm, face chồng nhau |
| | Overlap Vertex | vertex trùng vị trí (GLB hay bị) |
| | Non Manifold | cạnh có hơn 2 face, cạnh wire, vertex bowtie |
| | Zero Area / Zero Edge | face suy biến |
| | Loose Geometry | vertex hoặc cạnh rời |
| | Flipped Normals | face lật, hoặc mesh kín bị lộn trong ra ngoài |
| | Triangle Budget | số tam giác vượt ngưỡng (Settings) |
| UV | Missing UV | không có UV, hoặc UV của face dồn về một điểm |
| | Multiple UV Sets | số UV map vượt Max UV Sets |
| | Overlap UV | các UV island chồng nhau |
| | UV Out of Range | UV nằm ngoài khoảng 0–1 |
| Texture | Missing / Invalid Texture | node trống, file không tồn tại |
| | Unused / Empty Materials | không có material, slot rỗng, slot không dùng, slot trùng |
| | Texture Size | kích thước không phải lũy thừa của 2, hoặc lớn hơn Max Texture Size |
| | Texture Color Space | Normal/Roughness/Metallic cần Non-Color, Base Color cần sRGB |
| Scene | Hidden Objects | object bị ẩn (quét toàn scene) |
| | Frozen Transform | location, rotation, scale chưa về mặc định |
| | History | còn modifier, hoặc object chưa phải Mesh |
| | Pivot Bottom-Center | pivot chưa nằm ở đáy-giữa |
| | Units & Real Scale | scene không phải Metric với scale 1.0, hoặc kích thước ngoài khoảng cho phép |
| Naming | Default Name | `Mesh_0`, `geometry_0`, `Material.001`, `tripo_...` |
| | Naming Convention (UE) | `SM_`, `M_`/`MI_`, `T_`, chỉ dùng A-Z 0-9 _ |

Các ngưỡng (triangle budget, max texture size, số UV, kích thước min/max, prefix) chỉnh trong mục **Settings**.

## Test

Chạy test không cần mở Blender:
```
pip install bpy
python Technical_Release/Software/Blender/tests/test_validation.py
python Technical_Release/Software/Blender/tests/test_headless_validate.py
```
