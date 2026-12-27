# needed on windows or the AI model wont load. Because the model was trained on a linux machine, 
# it uses PosixPath, which is not available on Windows. This line makes it available.
import pathlib
pathlib.PosixPath = pathlib.WindowsPath

import sys
import os
import atexit
import math
import datetime
import torch
import torchaudio
from zeus.monitor import ZeusMonitor
import resemble_enhance.enhancer.inference
from resemble_enhance.enhancer.inference import denoise, enhance

# This uses the AI model that build.bat downloaded (the exe has it inside it).
# Without this it needs Git to download the model.

model_folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "model_repo", "enhancer_stage2")
if os.path.exists(model_folder):
    resemble_enhance.enhancer.inference.download = lambda: pathlib.Path(model_folder)

# This is only for the exe, it saves the log next to the exe and keeps the window open at the end.

if getattr(sys, "frozen", False):
    os.chdir(os.path.dirname(sys.executable))
    atexit.register(input, "Press enter to exit.")

# settings for zeus energy, 
# it limits the gpu to 2500 watts of energy usage.
# and it also writes the file to log energy usage to.

energy_limit = 2500 
log_file = "energy_log.txt"

# Runs the AI model in the chosen mode
# denoise "fast" mode is for noise removal only, this uses the least energy.
# "balanced" mode is for noise removal and enhancement, this uses more AI steps (nfe) and more energy.

def run_model(audio,sample_rate, which_mode):
    
    if which_mode == "fast":
        return denoise(audio, sample_rate, "cuda")
    elif which_mode == "balanced":
        return enhance(audio, sample_rate, "cuda", nfe=32, lambd=0.9, tau=0.1)
    else:
        return enhance(audio, sample_rate, "cuda", nfe=64, lambd=0.9, tau=0.1) 


# noise_level measures the background noise in decibels and then cuts the audio.
# It takes 0.5 second pieces, measures the loudness of each one and sorts them.
# It then takes the quietest 10% (the gaps between words), then converts that to decibels.

def noise_level(audio, sample_rate):
    piece_size = int(sample_rate * 0.5)
    loudness_list = []
    for start in range(0, len(audio) - piece_size, piece_size):
        piece = audio[start:start + piece_size]
        loudness = piece.pow(2).mean().sqrt().item()
        loudness_list.append(loudness)

    if len(loudness_list) == 0:
        return 0

    loudness_list.sort()
    quiet = loudness_list[int(len(loudness_list) * 0.1)]
    if quiet == 0:
        return -100
    return 20 * math.log10(quiet)

# choose_mode takes the first 5 seconds of audio to measure
# The energy usage of each mode, fast, balanced, and high.
# It will use whichever mode uses less than the energy limit is chosen
# Otherwise it defaults to fast mode.

def choose_mode(audio, sample_rate):
    sample = audio[:sample_rate * 5]
    sample_seconds = len(sample) / sample_rate
    for test_mode in ["high", "balanced", "fast"]:
        monitor.begin_window("test", restart=True)
        run_model(sample, sample_rate, test_mode)
        result = monitor.end_window("test")
        per_minute = result.total_energy / sample_seconds * 60
        print("  test " + test_mode + ": " + str(round(per_minute)) + " watts per minute")
        if per_minute <= energy_limit:
            return test_mode
    return "fast"


# write_log adds one line to the CSV log per cleaned file, which opens in Excel.
# It will write column headings first if the file is new
# Then swaps commas since its an unusable character so it doesnt break the columns.

def write_log(file, used_mode, seconds, energy, time_taken, noise_before, noise_after):
    if os.path.exists(log_file) == False:
        log = open(log_file, "w")

        log.write("date,file,mode,seconds,joules,time,noise_before_db,noise_after_db\n")
        log.close()
    file_name = os.path.basename(file).replace(",", " ")
    date = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    log = open(log_file, "a")
    log.write(date + "," + file_name + "," + used_mode + "," + str(seconds) + "," + str(energy) + ","
                + str(time_taken) + "," + str(noise_before) + "," + str(noise_after) + "\n")
    log.close()

# clean_file cleans one file from start to finish, loads it and makes it mono.
# It then picks the mode, if its auto, it will then run the AI while Zeus measures the energy.
# It then saves it as name_cleaned.wav, takes a note of the noise before and after.
# Then it will print a report that writes to the log, telling us the energy usage and the noise removed.

def clean_file(file):
    audio, sample_rate = torchaudio.load(file)
    audio = audio.mean(dim=0)
    seconds = round(len(audio) / sample_rate, 1)

    used_mode = mode
    if mode == "auto":
        used_mode = choose_mode(audio, sample_rate)
    print("  mode: " + used_mode)

    monitor.begin_window("clean", restart=True)
    cleaned_audio, new_sample_rate = run_model(audio, sample_rate, used_mode)
    result = monitor.end_window("clean")
    energy = round(result.total_energy, 1)
    time_taken = round(result.time, 1)

    name, ending = os.path.splitext(file)
    new_file = name + "_cleaned.wav"
    torchaudio.save(new_file, cleaned_audio.unsqueeze(0), new_sample_rate)

    noise_before = round(noise_level(audio, sample_rate), 1)
    noise_after = round(noise_level(cleaned_audio, new_sample_rate), 1)
    noise_removed = round(noise_before - noise_after, 1)

    per_second = energy / seconds
    print("  saved " + new_file)
    print("  energy used: " + str(energy) + " joules in " + str(time_taken) + " seconds")
    print("  that's " + str(round(per_second, 2)) + " joules per second of audio")
    print("  background noise: " + str(noise_before) + " dB -> " + str(noise_after) + " dB")
    print("  noise removed: " + str(noise_removed) + " dB")

    write_log(file, used_mode, seconds, energy, time_taken, noise_before, noise_after)
    return energy, noise_removed

#==============================================================
# This is the main program beneath this point,
# everything above are just functions that are called by the main program.
#==============================================================

# Graphics card check, it will stop with a message if there is no NVIDIA gpu, 
# Because the AI model is designed to run on NVIDIA GPUs, it will not run on CPU or AMD GPUs.

if torch.cuda.is_available() == False:
    print(" Error: no NVIDIA GPU detected, this program is designed to run on NVIDIA GPUs only.")
    input("Press enter to exit.")
    sys.exit()

# Finding the files and going through everything dropped into the program
# (sys.argv, skipping item 0 which is the program name). 
# Single files and the files inside folders are added if they're .wav or .flac files
# and if they've not already been cleaned.

files = []
for i in range(1, len(sys.argv)):
    item = sys.argv[i]
    if os.path.exists(item) == False:
        print(" Error: file or folder not found: " + item)
    elif os.path.isdir(item):
        for name in os.listdir(item):
            lower = name.lower()
            if (lower.endswith(".wav") or lower.endswith(".flac")) and "_cleaned" not in lower:
                files.append(os.path.join(item, name))

    else: 
        lower = item.lower()
        if lower.endswith("_cleaned.wav"):
            print("  skipping already cleaned file: " + item)
        elif lower.endswith(".wav") or lower.endswith(".flac"):
            files.append(item)
        else:
            print("not a wav or flac file " +item)

if len(files) == 0:
    print("no audio files to clean - drag a .wav or .flac file onto vocal_enhancer.bat")
    sys.exit()

# Choose the mode, the user will type a mode. 
# Pressing Enter or typing something unrecognised will use "fast" mode.

print("found " + str(len(files)) + " file(s) to clean")
print("modes: fast (least energy), balanced, high (best quality), auto (picks for you)")
mode = input("which mode? (press Enter for fast): ").strip().lower()
if mode == "":
    mode = "fast"
if mode != "fast" and mode != "balanced" and mode != "high" and mode != "auto":
    print ("didn't recognise '" + mode + "', using fast")
    mode = "fast"
if mode =="auto":
    print("auto mode will stay under " + str(energy_limit) + " joules per minute of audio")

# Set up Zeus and load the AI model, Zues will connect to the GPU 0
# (approx_instant_energy makes very quick jobs still get measured).
# Cleaning 1 second of silence loads the model now, so loading won't be counted in the first files energy

monitor = ZeusMonitor(gpu_indices=[0], approx_instant_energy=True)
print("loading the AI model...")
denoise(torch.zeros(44100), 44100, "cuda")

# This will clean every file one at a time saving the results for the summary.
# If one file fails, the error is shown and the rest still gets cleaned.
results = []
for i in range(len(files)):
    print("")
    print("cleaning " + os.path.basename(files[i]) + " (" + str(i + 1) + " of " + str(len(files)) +")")
    try:
        energy, noise_removed = clean_file(files[i])
        results.append([os.path.basename(files[i]), energy, noise_removed])
    except Exception as error:
        print("  failed: " + str(error))

# This is a summary that lists every files energy and noise removed, then the totals.

print("")
print("---------- summary ----------")
total_energy = 0
for result in results:
    print(result[0] + ": " + str(result[1]) + " joules, " + str(result[2]) + "dB of noise removed")
    total_energy = total_energy + result[1]

print("files cleaned: " + str(len(results)) + " of " + str(len(files)))
print ("total energy used: " + str(round(total_energy, 1)) + " joules")
if len(results) > 0: 
    print("average per file: " + str(round(total_energy / len(results), 1)) + "joules")
    print("results saved to " + log_file)