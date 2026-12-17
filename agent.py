#!/usr/bin/env python3
"""Run Microsoft Sico-GUI-2B as an Android agent on a mock phone, CPU only.

The model sees a screenshot, returns one action (tap, answer, status...).
The mock phone (phone/screens.json) hit-tests the tap and shows the next screen.
Standard library only. Needs a llama-server running Sico-GUI-2B (see README).
"""
import argparse
import base64
import json
import re
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
PHONE = json.loads((ROOT / "phone" / "screens.json").read_text())
SYSTEM = (ROOT / "prompts" / "system.txt").read_text()

GREY, BOLD, GREEN, RED, CYAN, RESET = "\033[90m", "\033[1m", "\033[32m", "\033[31m", "\033[36m", "\033[0m"


def ask_model(server, task, history, png):
    image = base64.b64encode(png.read_bytes()).decode()
    body = {
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": [
                {"type": "text", "text": f"Task:\n{task}\n\nHistory:\n" + "\n".join(history)},
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{image}"}},
            ]},
        ],
        "temperature": 0,
        "max_tokens": 400,
    }
    req = urllib.request.Request(f"{server}/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=900) as r:
        data = json.loads(r.read())
    msg = data["choices"][0]["message"]
    return (msg.get("reasoning_content") or "") + (msg.get("content") or ""), data.get("usage", {})


def block(tag, text):
    m = re.search(rf"<{tag}>(.*?)</{tag}>", text, re.S)
    return m.group(1).strip() if m else ""


def hit_test(screen, x, y):
    for zone in PHONE["screens"][screen]["zones"]:
        x1, y1, x2, y2 = zone["box"]
        if x1 <= x < x2 and y1 <= y < y2:
            return zone
    return None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("task", nargs="?", default="Turn on Wi-Fi")
    p.add_argument("--server", default="http://127.0.0.1:8080")
    p.add_argument("--max-steps", type=int, default=6)
    args = p.parse_args()

    screen, history, steps = PHONE["start"], [], []
    print(f"{BOLD}Task:{RESET} {args.task}\n")
    t_run = time.time()

    for n in range(1, args.max_steps + 1):
        png = ROOT / "phone" / "shots" / f"{screen}.png"
        print(f"{CYAN}Step {n}{RESET} {GREY}screen = {screen}{RESET}")
        t0 = time.time()
        raw, usage = ask_model(args.server, args.task, history, png)
        dt = time.time() - t0
        summary, call = block("summary", raw), block("tool_call", raw)
        try:
            action = json.loads(call)
        except json.JSONDecodeError:
            print(f"  {RED}unparsable action:{RESET} {call!r}")
            steps.append({"step": n, "screen": screen, "raw": raw, "seconds": round(dt, 1)})
            break
        print(f"  {GREY}model:{RESET} {summary}")
        print(f"  {BOLD}action:{RESET} {json.dumps(action)}  {GREY}({dt:.1f} s, {usage.get('prompt_tokens', '?')} tokens in){RESET}")
        step = {"step": n, "screen": screen, "summary": summary, "action": action,
                "seconds": round(dt, 1), "usage": usage, "raw": raw}
        steps.append(step)
        history.append(f"Step {n}: {summary}")

        kind = action.get("action_type")
        if kind in ("click", "double_tap", "long_press"):
            nx, ny = action["coordinate"]
            x, y = nx / 1000 * PHONE["width"], ny / 1000 * PHONE["height"]
            zone = hit_test(screen, x, y)
            step["pixel"] = [round(x), round(y)]
            step["hit"] = zone["name"] if zone else None
            if zone:
                print(f"  {GREEN}tap ({x:.0f}, {y:.0f}) -> {zone['name']}{RESET}\n")
                screen = zone["goto"]
            else:
                print(f"  {RED}tap ({x:.0f}, {y:.0f}) -> nothing here{RESET}\n")
        elif kind == "answer":
            print(f"\n{BOLD}{GREEN}Answer: {action['text']}{RESET}")
            break
        elif kind == "status":
            ok = screen == PHONE["goal_screen"]
            print(f"\n{BOLD}{GREEN if ok else RED}Model says: {action['goal_status']} | Wi-Fi really on: {ok}{RESET}")
            break
        else:
            print(f"  {GREY}(action not simulated by the mock phone){RESET}\n")

    total = time.time() - t_run
    print(f"{GREY}Total: {total:.0f} s on CPU{RESET}")
    out = ROOT / "runs" / time.strftime("run-%Y%m%d-%H%M%S.json")
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({"task": args.task, "final_screen": screen,
                               "goal_reached": screen == PHONE["goal_screen"],
                               "total_seconds": round(total, 1), "steps": steps}, indent=2))
    print(f"{GREY}Log: {out.relative_to(ROOT)}{RESET}")


if __name__ == "__main__":
    main()
