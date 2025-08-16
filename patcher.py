import argparse
import sys
import os
import subprocess
import shutil
from termcolor import colored
from dotenv import load_dotenv

load_dotenv(dotenv_path=os.path.join(os.path.dirname(__file__), '.env'))  # <-- Add this line

TEMP_PATH = os.getenv("TEMP_PATH", "/tmp/")
TEMP_APK_FILE = os.path.join(TEMP_PATH, "temp.apk")
KEYSTORE = os.getenv("KEYSTORE")
KS_PASS = os.getenv("KEYSTORE_PASSWORD")
APKTOOL_JAR = os.getenv("APKTOOL_JAR")


def parse_input():
    parser = argparse.ArgumentParser(description="Parse input arguments for the patcher script.")
    parser.add_argument("--target_apk", "-t", required = True, help="Target APK (required)")
    parser.add_argument("--frida", "-f", action="store_true", help="Inject Frida (optional)")
    parser.add_argument("--output", "-o", default="output.apk", help="Output APK file name (default: output.apk)")
    args = parser.parse_args()

    if not os.path.isfile(args.target_apk):
        print(colored(f"Error: '{args.target_apk}' is not a valid file.", file=sys.stderr), "red")
        sys.exit(1)
    else: 
        args.target_apk = os.path.abspath(args.target_apk)

    return args.target_apk, args.frida, args.output

def decompileApk(target_apk, destination_folder):
    """
    Decompile the APK using apktool.
    """
    if os.path.exists(destination_folder):
        print(colored(f"Removing existing folder: {destination_folder}", "yellow"))
        shutil.rmtree(destination_folder)
    print(colored(f"Decompiling APK to {destination_folder}", "green"))
    cmd = ["java", "-jar", APKTOOL_JAR, "d", target_apk, "-o", destination_folder]
    print(colored(f"Running command: {' '.join(cmd)}", "yellow"))  # <-- Add this line
    result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    if result.returncode != 0:
        print(colored("Error decompiling APK:", "red"), file=sys.stderr)
        print(colored(result.stderr, "red"), file=sys.stderr)
        sys.exit(1)
    else:
        print(colored(f"APK decompiled successfully at {destination_folder}", "green"))

def findManifest(apk_folder):
    """
    Find the AndroidManifest.xml file in the given APK folder.
    """
    manifest_path = os.path.join(apk_folder, "AndroidManifest.xml")
    if not os.path.isfile(manifest_path):
        print(colored(f"Error: 'AndroidManifest.xml' not found in '{apk_folder}'.", file=sys.stderr), "red")
        sys.exit(1)
    return manifest_path

def fixColors(decompiled_folder): 
    colors_file = os.path.join(decompiled_folder, "res/values-v34/colors.xml")
    if not os.path.isfile(colors_file):
        print(colored(f"Error: 'colors.xml' not found in '{decompiled_folder}/res/values-v34'.", file=sys.stderr), "red")
        sys.exit(1)
    else: 
        print(colored("Fixing colors file...", "blue"))
        with open(colors_file, "r", encoding="utf-8") as f:
            content = f.read()
        content = content.replace("@android", "@*android")
        with open(colors_file, "w", encoding="utf-8") as f:
            f.write(content)
        
def buildApk(decompiled_folder):
    """
    Build the APK using the provided manifest path and optional Frida injection.
    """
    print(colored("Building APK...", "blue"))
    if os.path.exists(TEMP_APK_FILE):
        print(colored(f"Removing existing file: {TEMP_APK_FILE}", "yellow"))
        os.remove(TEMP_APK_FILE)
    cmd = ["java", "-jar", APKTOOL_JAR, "b", decompiled_folder, "-o", TEMP_APK_FILE]
    print(colored(f"Running command: {' '.join(cmd)}", "yellow"))
    result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    if result.returncode != 0:
        print(colored("Error building APK:", "red"), file=sys.stderr)
        print(colored(result.stderr, "red"), file=sys.stderr)
        sys.exit(1)
    else:
        print(colored("APK built successfully.", "green"))
    
def alignApk(apk_file):
    """
    Align the APK using zipalign.
    """
    print(colored("Aligning APK...", "blue"))
    result = subprocess.run(
        ["zipalign", "-p", "4", TEMP_APK_FILE, apk_file],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    if result.returncode != 0:
        print(colored("Error aligning APK:", "red"), file=sys.stderr)
        print(colored(result.stderr, "red"), file=sys.stderr)
        sys.exit(1)
    else:
        print(colored("APK aligned successfully.", "green"))
    
def signApk(apk_file):
    """
    Sign the APK using apksigner.
    """ 
    print(colored("Signing APK...", "blue"))
    result = subprocess.run(
        [
            "apksigner", "sign",
            "--ks", KEYSTORE,
            "--ks-pass", f"pass:{KS_PASS}",
            apk_file
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True
    )
    if result.returncode != 0:
        print(colored("Error signing APK:", "red"), file=sys.stderr)
        print(colored(result.stderr, "red"), file=sys.stderr)
        sys.exit(1)
    else:
        print(colored(f"APK signed successfully! Patched APK is stored in {apk_file}", "green"))
    
def main():
    src_apk_location, addFrida, output_file = parse_input()

    apk_name = src_apk_location.split("/")[-1].split(".")[-2]
    temp_decompile_folder = os.path.join(TEMP_PATH, f"{apk_name}_decompiled")

    decompileApk(src_apk_location, temp_decompile_folder)

    fixColors(temp_decompile_folder)

    buildApk(temp_decompile_folder)

    patched_apk_file = os.path.join(os.getcwd(), output_file)

    alignApk(patched_apk_file)

    signApk(patched_apk_file)

    # manifest_path = findManifest(temp_decompile_folder)


if __name__ == "__main__":
    main()