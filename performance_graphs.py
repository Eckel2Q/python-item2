"""
Usage:
    python performance_graphs.py --input performance_profile.json

Requires:
    matplotlib
"""
import argparse
import json
import os
import matplotlib.pyplot as plt

def load_profile(path):
    with open(path, "r") as f:
        return json.load(f)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default="performance_profile.json")
    args = parser.parse_args()
    data = load_profile(args.input)
    output_dir = os.path.dirname(os.path.abspath(__file__))

    frame_times = data.get("frame_times", [])
    update_times = data.get("update_deterministic_times", [])
    input_times = data.get("input_times", [])
    collision_times = data.get("collision_times", [])
    render_times = data.get("render_times", [])

    plt.figure(figsize=(10, 4))
    plt.plot(frame_times, label="total")
    plt.title("Total Frame Times")
    plt.xlabel("Frame")
    plt.ylabel("Seconds")
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "total_frame_times.png"))
    plt.close()

    plt.figure(figsize=(10, 4))
    plt.plot(update_times, label="update_deterministic")
    plt.plot(input_times, label="input_processing")
    plt.plot(collision_times, label="collision_detection")
    plt.plot(render_times, label="render")
    plt.title("Component Times")
    plt.xlabel("Frame")
    plt.ylabel("Seconds")
    plt.legend()
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "component_times.png"))
    plt.close()

    plt.figure(figsize=(8, 4))
    plt.hist(frame_times, bins=40)
    plt.title("Frame Time Distribution")
    plt.xlabel("Seconds")
    plt.ylabel("Count")
    plt.tight_layout()
    plt.savefig(os.path.join(output_dir, "frame_time_histogram.png"))
    plt.close()

if __name__ == "__main__":
    main()
