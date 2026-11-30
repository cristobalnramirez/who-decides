#!/usr/bin/env python3
"""Run the FERC fetcher against saved Federal Register responses instead of
the network. For testing only, where the network can't reach the API.

The capture file is JSON: {"captured_at": "...", "responses": {url: body}}.
Every URL the fetcher asks for must be in it, robots.txt included; a missing
URL is an error, so the replay can't quietly skip anything.

Usage:  python scripts/replay_ferc.py CAPTURE.json --since YYYY-MM-DD --today YYYY-MM-DD
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.robotparser
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import fetch_ferc  # noqa: E402


class Replay:
    def __init__(self, responses: dict[str, str]) -> None:
        self.responses = responses
        self.requested: list[str] = []
        self.robots = urllib.robotparser.RobotFileParser()
        self.robots.parse(self._get(fetch_ferc.HOST + "/robots.txt").splitlines())

    def _get(self, url: str) -> str:
        self.requested.append(url)
        if url not in self.responses:
            raise KeyError(f"not in capture: {url}")
        return self.responses[url]

    def get(self, url: str) -> str:
        if not self.robots.can_fetch(fetch_ferc.USER_AGENT, url):
            raise PermissionError(f"robots.txt disallows {url}")
        return self._get(url)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("capture", type=Path)
    ap.add_argument("--since", type=date.fromisoformat, required=True)
    ap.add_argument("--today", default=date.today().isoformat())
    ap.add_argument("--out", type=Path, default=fetch_ferc.OUT_PATH)
    args = ap.parse_args()
    cap = json.loads(args.capture.read_text(encoding="utf-8"))
    net = Replay(cap["responses"])
    result = fetch_ferc.run(net, args.since, args.today)
    result["source"] += f" — replayed from capture taken {cap.get('captured_at')}"
    if cap.get("captured_at"):
        result["fetched_at"] = cap["captured_at"]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Replay: {len(net.requested)} URLs read, {result['documents_seen']} notices, "
          f"{len(result['events'])} events, skipped {result['skipped']}")


if __name__ == "__main__":
    main()
