@echo off
rem This installs everything, downloads the AI model and makes Cleanerator.exe.
rem You need Python 3.11, an internet connection and about 15GB of free space.
cd /d "%~dp0"
set PY=.venv\Scripts\python.exe
set MODEL=model_repo\enhancer_stage2
set URL=https://huggingface.co/ResembleAI/resemble-enhance/resolve/main/enhancer_stage2
set DEEPSPEED=https://files.pythonhosted.org/packages/b8/a2/201f57d766b23af6b66769d7dc633816ca766f79ba37e0e4a325eca763b0/deepspeed-0.12.4.tar.gz

if not exist %PY% py -3.11 -m venv .venv || goto failed
%PY% -m pip install -r requirements.txt || goto failed
%PY% -m pip install --no-deps resemble-enhance==0.0.1 || goto failed
%PY% -m pip install hjson ninja packaging psutil py-cpuinfo pydantic pyinstaller==6.22.3 || goto failed

rem DeepSpeed's own installer needs developer mode, copying its folder works without it.
if not exist .venv\Lib\site-packages\deepspeed (
    curl -fL %DEEPSPEED% -o deepspeed.tar.gz || goto failed
    tar -xf deepspeed.tar.gz -C .venv\Lib\site-packages --strip-components=1 deepspeed-0.12.4/deepspeed || goto failed
    del deepspeed.tar.gz
)

if not exist %MODEL%\ds\G\default mkdir %MODEL%\ds\G\default
if not exist %MODEL%\hparams.yaml curl -fL %URL%/hparams.yaml -o %MODEL%\hparams.yaml || goto failed
if not exist %MODEL%\ds\G\default\mp_rank_00_model_states.pt (
    curl -fL %URL%/ds/G/default/mp_rank_00_model_states.pt -o %MODEL%\model.part || goto failed
    move %MODEL%\model.part %MODEL%\ds\G\default\mp_rank_00_model_states.pt || goto failed
)

rem The AI library reads its own source code when it starts, so those folders get added too.
%PY% -m PyInstaller --noconfirm --clean --onedir --console --name Cleanerator --collect-submodules deepspeed.ops.op_builder --collect-submodules zeus --add-data "model_repo;model_repo" --add-data ".venv\Lib\site-packages\deepspeed;deepspeed" --add-data ".venv\Lib\site-packages\resemble_enhance;resemble_enhance" cleaner.py || goto failed

echo.
echo Done! The program is dist\Cleanerator\Cleanerator.exe
echo Keep the whole Cleanerator folder together, the exe needs the _internal folder next to it.
pause
exit /b 0

:failed
echo.
echo Something went wrong, the error is above.
pause
exit /b 1
