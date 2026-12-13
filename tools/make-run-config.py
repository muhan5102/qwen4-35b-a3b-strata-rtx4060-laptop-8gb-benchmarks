"""Validate prepared files and write a separate Strata native run config."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("model", choices=("iq4", "q2"))
    ap.add_argument("--shards", type=Path, required=True, help="folder containing both original GGUF shards")
    ap.add_argument("--prepared", type=Path, required=True, help="folder with trunk40.gguf, pack, mtp, tokenizer and expert profile")
    ap.add_argument("--engine", type=Path, required=True, help="strata.exe from the NVIDIA CUDA 13 q4-lite bundle")
    for flag in ("pack", "trunk", "tokenizer", "mtp", "expert-profile"):
        ap.add_argument("--"+flag, type=Path, help="optional path for an already prepared artifact")
    ap.add_argument("--out", type=Path, required=True, help="new run-config filename; never overwritten")
    ap.add_argument("--verify-sha256", action="store_true", help="hash both full GGUF shards, which may take a while")
    a = ap.parse_args()
    try:
        build(a)
    except (OSError, ValueError) as err:
        ap.exit(2, f"{err}\n")


def build(a):
    meta = json.loads((ROOT / "profiles/windows-assets.json").read_text(encoding="utf-8"))
    p = json.loads((ROOT / f"profiles/{a.model}.json").read_text(encoding="utf-8"))
    f = meta["models"][a.model]
    engine = a.engine.resolve(strict=True)
    pinned_engine = meta["engine"]
    if not engine.is_file() or engine.name.lower() != pinned_engine["filename"].lower():
        raise ValueError("Select strata.exe from the pinned Windows q4-lite CUDA package.")
    if engine.stat().st_size != pinned_engine["bytes"] or digest(engine) != pinned_engine["sha256"]:
        raise ValueError("Engine checksum mismatch: use the pinned Windows q4-lite CUDA package in the guide.")
    base = a.prepared.resolve(strict=True)
    shards = []
    for i, info in enumerate(f["shards"], 1):
        name = f'Qwen4-35B-A3B-abliterated-{f["tier"]}-{i:05d}-of-00002.gguf'
        path = (a.shards / name).resolve(strict=True)
        if not path.is_file() or path.stat().st_size != info["bytes"]:
            raise ValueError(f"Unexpected shard size: {name}")
        if a.verify_sha256 and digest(path) != info["sha256"]:
            raise ValueError(f"SHA-256 mismatch: {name}; use the pinned revision in the guide.")
        shards.append(path)
    pack = (a.pack or base / "pack").resolve()
    trunk = (a.trunk or base / "trunk40.gguf").resolve()
    tokenizer = (a.tokenizer or base / "tokenizer").resolve()
    mtp = (a.mtp or base / "mtp").resolve()
    expert = (a.expert_profile or base / "expert-profile-40x256.bin").resolve()
    required = [trunk, expert]
    required += [pack / f for f in ("dense.bin", "index.txt")]
    required += [tokenizer / f for f in ("vocab.json", "merges.txt", "tokenizer.json", "token_type.json", "chat_template.jinja")]
    required += [mtp / f for f in ("dense.bin", "dense.txt", "experts.bin", "experts.txt")]
    for path in required:
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Missing prepared artifact: {path.name}")
    checks = [(expert, meta["common"]["expert-profile-40x256.bin"])]
    checks += [(mtp / k, v) for k, v in f["draft"].items()]
    checks += [(tokenizer / k, v) for k, v in meta.get("tokenizer", {}).items()]
    for path, sha in checks:
        if digest(path) != sha:
            raise ValueError(f"Prepared SHA-256 mismatch: {path.name}; this is not the benchmark variant.")
    mapping = {
        "<PACK_DIR>": pack, "<TRUNK40_GGUF>": trunk,
        "<PLE_SHARD_2>": shards[1], "<EXPERT_PROFILE_40x256>": expert,
        "<MATCHED_MTP_DIR>": mtp,
    }
    args = [str(mapping[v]) if v in mapping else v for v in p["args"]]
    if any(v.startswith("<") for v in args):
        raise ValueError("An unknown placeholder remains.")
    out = a.out.resolve()
    result = dict(
        exe=str(engine), cwd=str(engine.parent), args=args, tokenizer=str(tokenizer),
        model_name=p["model_id"], arch="qwen4exp_q4_lite", lib_dirs=[str(engine.parent)],
        log=str(out.with_suffix(".log")), host="127.0.0.1", port=8095,
        drafting="mtp", mtp=True, thinking="off", effort="off", env=p.get("env", {}),
    )
    with out.open("x", encoding="utf-8", newline="\n") as f_out:
        json.dump(result, f_out, ensure_ascii=False, indent=2)
        f_out.write("\n")
    print(f"Engine and required artifacts verified; new config created ({p['model_id']}).")


if __name__ == "__main__":
    main()
