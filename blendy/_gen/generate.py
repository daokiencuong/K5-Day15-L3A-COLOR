"""Generate the 16 food cutouts from pollinations.ai, respecting its 45s free rate limit.

Parses the JSON error body for the exact `Retry after Ns` hint rather than guessing.
"""
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

OUT = Path(__file__).parent / "raw"
OUT.mkdir(exist_ok=True)

STYLE = ("premium realistic food photography, soft studio lighting, "
         "viewed from a consistent 45 degree angle, isolated on a pure white "
         "seamless background, no text, no logos, centered, sharp focus")

ITEMS = {
    "pho_main": "A Vietnamese pho beef noodle soup in a dark brown ceramic bowl, rich broth, beef slices, green herbs, lime",
    "buncha_main": "Vietnamese bun cha, grilled pork patties and pork belly slices with rice vermicelli noodles in a white bowl, herbs",
    "banhxeo_main": "A golden crispy Vietnamese banh xeo crepe folded in half, shrimp and bean sprouts visible, on a white plate",
    "bunrieu_main": "Vietnamese bun rieu noodle soup with crab meatballs, tomato broth, rice vermicelli and herbs in a bowl",
    "pho_cilantro": "A fresh cilantro coriander sprig",
    "pho_lime": "A fresh lime wedge cut fruit",
    "pho_sprouts": "A small pile of fresh bean sprouts",
    "buncha_pork": "Grilled Vietnamese pork belly slices",
    "buncha_papaya": "Shredded pickled green papaya",
    "buncha_herbs": "Fresh Vietnamese herbs lettuce and mint leaves",
    "banhxeo_shrimp": "A single fresh raw shrimp",
    "banhxeo_sprouts": "A small pile of fresh bean sprouts",
    "banhxeo_herbs": "Fresh Vietnamese aromatic herbs leaves",
    "bunrieu_crab": "Vietnamese crab meatball patty",
    "bunrieu_tomato": "A fresh ripe red tomato wedge",
    "bunrieu_herbs": "Fresh Vietnamese water spinach and herbs",
}


def retry_delay(err):
    """Read the exact `Retry after Ns` hint from the service's JSON error body."""
    try:
        body = err.read().decode("utf-8", "replace")
        msg = json.loads(body).get("error", {}).get("message", "")
        if "Retry after " in msg:
            return int(msg.split("Retry after ")[1].split("s")[0]) + 4
    except Exception:
        pass
    return 50


def fetch(name, subject):
    dest = OUT / (name + ".jpg")
    prompt = f"{subject}. {STYLE}."
    url = "https://image.pollinations.ai/prompt/" + urllib.parse.quote(prompt, safe="")
    for attempt in range(8):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=150) as resp:
                data = resp.read()
            if len(data) < 5000:
                raise ValueError(f"small response {len(data)}")
            dest.write_bytes(data)
            print(f"OK {name} {len(data)} bytes", flush=True)
            return True
        except urllib.error.HTTPError as e:
            wait = retry_delay(e)
            print(f"retry {name} attempt {attempt+1}: HTTP {e.code}, wait {wait}s", flush=True)
            time.sleep(wait)
        except Exception as e:
            print(f"retry {name} attempt {attempt+1}: {str(e)[:100]}, wait 50s", flush=True)
            time.sleep(50)
    print("FAILED", name, flush=True)
    return False


manifest = []
for name, subject in ITEMS.items():
    dest = OUT / (name + ".jpg")
    if dest.exists() and dest.stat().st_size > 5000:
        print("skip existing", name, flush=True)
    else:
        fetch(name, subject)
    if dest.exists() and dest.stat().st_size > 5000:
        manifest.append({"name": name, "file": str(dest)})
    time.sleep(47)

(OUT / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
print("DONE", len(manifest), "images", flush=True)
