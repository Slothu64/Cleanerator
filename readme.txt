The Cleanerator -

The Cleanerator will remove background noise and spillage from vocal recordings using the 
Resemble Enhance AI model! Zeus measures how much energy the graphics card uses,
so you can compare the energy cost of each mode!

Drag ".wav" or ".flac" files, or whole folders, onto "vocal_enhancer.bat"
and a cleaned copy is saved next to each one as "name_cleaned.wav".

Requirements -

You will need windows 10 or 11
Any NVIDIA graphics card (I tested it on an RTX 3060 and runs smoothly)
Python 3.11, Newer versions wont work with these libraries
About 6GB of free space

How to Setup -

Open Powershell and run these commands in order

1. py -3.11 -m venv .venv
   .\.venv\Scripts\Activate.ps1

2. python -m pip install --upgrade pip
   pip install -r requirements.txt

You will then need to instal DeepSpeed as Resemble Enhance needs it,
you will need to turn on developer mode on the computer by going
Settings > System > For Developers > Turn On

Then paste this into Powershell to install DeepSpeed

 4. cd $HOME\Downloads
Invoke-WebRequest -Uri 
https://files.pythonhosted.org/packages/b8/a2/201f57d766b23af6b66769d7dc633816ca766f79ba37e0e4a325eca763b0/deepspeed-0.12.4.tar.gz -OutFile deepspeed-0.12.4.tar.gz
tar -xf deepspeed-0.12.4.tar.gz
Remove-Item -Recurse -Force .\deepspeed-0.12.4\deepspeed\ops\csrc, .\deepspeed-0.12.4\deepspeed\ops\op_builder, .\deepspeed-0.12.4\deepspeed\accelerator
$env:DS_BUILD_OPS="0"
pip install .\deepspeed-0.12.4

Lastly, install Resemble Enhance -

 5. cd cleanerator
    pip install --no-deps resemble-enhance==0.0.1
