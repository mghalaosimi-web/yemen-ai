"""Training-only vulnerable patterns; scanned as source text and never executed."""
import hashlib
import pickle
import subprocess
import yaml
import requests

API_TOKEN = "training-only-placeholder"

def unsafe_examples(blob, config, url):
    subprocess.run("echo training", shell=True)
    pickle.loads(blob)
    yaml.load(config)
    hashlib.md5(blob).hexdigest()
    requests.get(url, verify=False)
