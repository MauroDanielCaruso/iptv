#!/usr/bin/env python3
"""Regenera las URLs HLS de los canales que salen de vivos de YouTube.

Los manifests de googlevideo vencen a las ~6 h y quedan atados a la IP pública
que los pidió, así que este script tiene que correr seguido (cron) y desde la
misma red donde se mira la lista.

Para cada canal de config.youtube.json:
- busca su entrada en lista.m3u por nombre (prefiere la que ya tiene URL de
  googlevideo; si no, la primera con ese nombre; si no hay, la agrega arriba);
- pide el manifest con yt-dlp y lo valida antes de escribirlo;
- si algo falla, deja la URL anterior.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import requests

UA = {"User-Agent": "Mozilla/5.0"}


def entry_name(extinf: str) -> str:
    return extinf.split(",", 1)[1].strip() if "," in extinf else ""


def parse_entries(lines):
    """Devuelve [(idx_extinf, idx_url, nombre)]."""
    out = []
    i = 0
    while i < len(lines):
        if lines[i].startswith("#EXTINF"):
            j = i + 1
            while j < len(lines) and (not lines[j].strip() or lines[j].strip().startswith("#")):
                j += 1
            if j < len(lines) and lines[j].strip().startswith("http"):
                out.append((i, j, entry_name(lines[i])))
            i = j
        i += 1
    return out


def find_url_idx(lines, name):
    matches = [e for e in parse_entries(lines) if e[2].lower() == name.lower()]
    for _, url_i, _ in matches:
        if "googlevideo.com" in lines[url_i]:
            return url_i
    return matches[0][1] if matches else None


def resolve(url: str) -> str:
    out = subprocess.run(
        ["yt-dlp", "--js-runtimes", "node", "--skip-download", "--no-warnings", "--force-ipv4",
         "-f", "bv*[protocol^=m3u8]/b[protocol^=m3u8]",
         "--print", "%(is_live)s|%(manifest_url)s", url],
        capture_output=True, text=True, timeout=180,
    )
    lines = [l.strip() for l in out.stdout.splitlines() if "|" in l]
    if not lines:
        raise RuntimeError((out.stderr.strip().splitlines() or ["sin salida"])[-1])
    is_live, manifest = lines[-1].split("|", 1)
    if is_live != "True":
        raise RuntimeError(f"no está en vivo (is_live={is_live})")
    if not manifest.startswith("http"):
        raise RuntimeError("yt-dlp no devolvió manifest HLS")
    return manifest


def validate(manifest: str) -> None:
    r = requests.get(manifest, headers=UA, timeout=15)
    if r.status_code != 200 or "#EXTM3U" not in r.text[:200]:
        raise RuntimeError(f"manifest inválido (HTTP {r.status_code})")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--playlist", default="lista.m3u")
    ap.add_argument("--config", default="config.youtube.json")
    ap.add_argument("--apply", action="store_true", help="Escribe los cambios en la playlist")
    args = ap.parse_args()

    playlist = Path(args.playlist)
    channels = json.loads(Path(args.config).read_text(encoding="utf-8"))["channels"]
    lines = playlist.read_text(encoding="utf-8", errors="ignore").splitlines()

    inserts, changed, failed = [], 0, 0
    for ch in channels:
        try:
            manifest = resolve(ch["url"])
            validate(manifest)
        except Exception as e:
            failed += 1
            print(f"FAIL {ch['name']}: {e}")
            continue
        idx = find_url_idx(lines, ch["name"])
        if idx is None:
            inserts += [ch["extinf"], manifest]
            print(f"NEW  {ch['name']}")
        else:
            lines[idx] = manifest
            print(f"OK   {ch['name']}")
        changed += 1

    if inserts:
        head = 1 if lines and lines[0].startswith("#EXTM3U") else 0
        lines[head:head] = inserts

    print(f"actualizados: {changed} | fallidos: {failed}")
    if args.apply and changed:
        playlist.write_text("\n".join(lines) + "\n", encoding="utf-8")
    elif not args.apply:
        print("Dry-run. Usá --apply para guardar")
    return 0 if changed or not channels else 1


if __name__ == "__main__":
    sys.exit(main())
