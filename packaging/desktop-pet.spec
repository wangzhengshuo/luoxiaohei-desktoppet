# Build two entry points with shared DLLs: the silent pet and its hidden voice worker.
from pathlib import Path
import os
import sys
import PyInstaller
from PyInstaller.utils.hooks import collect_all,collect_submodules,collect_data_files,copy_metadata

root=Path(SPECPATH).parent
model_name='vosk-model-small-cn-0.22'
model=Path(os.environ.get('LUOXIAOHEI_VOICE_MODEL',str(root/'data'/model_name)))
if not (model/'am'/'final.mdl').is_file():
    raise SystemExit('Voice model not found. Run setup_voice.py or set LUOXIAOHEI_VOICE_MODEL.')
assets=['sprites.png','locomotion.png','reactions.png','expressions.png',
        'motion-tweens.npz','appearance-lock.json','xiaohei.ico']
data=[(str(root/'assets'/'xiaohei'/name),'assets/xiaohei') for name in assets]
distributions=['Pillow','numpy','pystray','six','typing_extensions',
    'winrt-runtime','winrt-Windows.Media.Control','winrt-Windows.Media',
    'winrt-Windows.Foundation','winrt-Windows.Foundation.Collections',
    'vosk','sounddevice','cffi','pycparser','requests','certifi','charset-normalizer',
    'idna','urllib3','srt','tqdm','colorama','websockets','setuptools','packaging','pyinstaller']
for name in distributions:data+=copy_metadata(name)
data+=collect_data_files('setuptools',includes=['**/*.dist-info/**','**/LICENSE*','**/COPYING*','**/NOTICE*'])
data.append((str(root/'packaging'/'licenses'),'licenses/components'))
for path,destination in [
    (Path(sys.base_prefix)/'LICENSE.txt','licenses/python'),
    (Path(sys.base_prefix)/'tcl'/'tcl8.6'/'license.terms','licenses/tcl'),
    (Path(sys.base_prefix)/'tcl'/'tk8.6'/'license.terms','licenses/tk'),
    (Path(PyInstaller.__file__).parent/'COPYING.txt','licenses/pyinstaller')]:
    if path.is_file():data.append((str(path),destination))
winrt_modules=collect_submodules('winrt')
pet=Analysis([str(root/'main.py')],pathex=[str(root)],binaries=[],datas=data,
    hiddenimports=['pystray._win32']+winrt_modules,
    hookspath=[],runtime_hooks=[],excludes=['cv2','matplotlib','torch','pip'],noarchive=False)
vosk_data,vosk_binaries,vosk_hidden=collect_all('vosk')
audio_data,audio_binaries,audio_hidden=collect_all('_sounddevice_data')
voice=Analysis([str(root/'voice_entry.py')],pathex=[str(root)],
    binaries=vosk_binaries+audio_binaries,
    datas=vosk_data+audio_data+[(str(model),'models/'+model_name)],
    hiddenimports=vosk_hidden+audio_hidden+['_cffi_backend'],
    hookspath=[],runtime_hooks=[],excludes=['cv2','matplotlib','torch','pip'],noarchive=False)
pet_pyz=PYZ(pet.pure)
voice_pyz=PYZ(voice.pure)
pet_exe=EXE(pet_pyz,pet.scripts,[],exclude_binaries=True,name='罗小黑桌宠',
    debug=False,bootloader_ignore_signals=False,strip=False,upx=False,console=False,
    icon=str(root/'assets'/'xiaohei'/'xiaohei.ico'),
    version=str(root/'packaging'/'windows-version.txt'),contents_directory='_internal')
voice_exe=EXE(voice_pyz,voice.scripts,[],exclude_binaries=True,name='luoXiaohei-voice',
    debug=False,bootloader_ignore_signals=False,strip=False,upx=False,console=True,
    contents_directory='_internal')
bundle=COLLECT(pet_exe,voice_exe,pet.binaries,pet.datas,voice.binaries,voice.datas,
    strip=False,upx=False,name='luoxiaohei-deskpet')
