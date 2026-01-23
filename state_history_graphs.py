"""
Usage:
    python state_history_graphs.py --input state_history.jsonl

Requires:
    matplotlib
"""
import argparse
import json
import os
import matplotlib.pyplot as plt

def load_history(path):
    records = []
    with open(path, "r") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            records.append(json.loads(line))
    return records

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="state_history.jsonl")
    args = parser.parse_args()
    records = load_history(args.input)
    output_dir = os.path.dirname(os.path.abspath(__file__))

    current_frames = [r.get("current_frame", 0) for r in records]
    confirmed_frames = [r.get("confirmed_frame", 0) for r in records]
    p1_x = [r.get("player1_x", 0) for r in records]
    p1_health = [r.get("player1_health", 0) for r in records]
    p2_y_velocity = [r.get("player2_y_velocity", 0) for r in records]

    plt.figure(figsize=(10, 4))
    plt.plot(current_frames, label="current_frame")
    plt.plot(confirmed_frames, label="confirmed_frame")
    plt.title("Frame Sync History")
    plt.xlabel("Log Entry")
    plt.ylabel("Frame")
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "frame_sync_history.png"))
    plt.close()

    plt.figure(figsize=(10, 4))
    plt.plot(p1_x, label="player1_x")
    plt.plot(p1_health, label="player1_health")
    plt.plot(p2_y_velocity, label="player2_y_velocity")
    plt.title("Character Stats History")
    plt.xlabel("Log Entry")
    plt.ylabel("Value")
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "character_stats_history.png"))
    plt.close()

if __name__ == "__main__":
    main()
