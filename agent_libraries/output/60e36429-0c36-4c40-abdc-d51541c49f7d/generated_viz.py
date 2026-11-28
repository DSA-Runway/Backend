import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import json, os

# Setup environment
os.makedirs("frames", exist_ok=True)
arr = [12, 25, 38, 44, 57, 62, 73, 89]
target = 44

storyboard = {
  "frames": [
    {
      "id": 0,
      "title": "Initialization",
      "concept": "Initialization",
      "algorithm_step": "step_1",
      "why": "We must define the search space to cover the entire array before we begin narrowing it down.",
      "narration": "To find the number 44, we start with our search range spanning the entire sorted array. We set a left pointer at index 0 and a right pointer at the last index, 7.",
      "visual_state": {"pointers": {"left": 0, "right": 7}, "highlight": [0, 7], "notes": "Setting boundaries for the entire array [12, 25, 38, 44, 57, 62, 73, 89]"}
    },
    {
      "id": 1,
      "title": "Calculate Midpoint",
      "concept": "Pivot Selection",
      "algorithm_step": "step_2",
      "why": "The midpoint allows us to split the search space and determine which half to discard.",
      "narration": "Next, we calculate the middle index. With left at 0 and right at 7, the integer division result is index 3, where the value is 44.",
      "visual_state": {"pointers": {"left": 0, "right": 7, "mid": 3}, "highlight": [3], "notes": "Calculating mid: (0 + 7) / 2 = 3"}
    },
    {
      "id": 2,
      "title": "Comparison and Success",
      "concept": "Binary Split",
      "algorithm_step": "step_3",
      "why": "Comparing the target to the midpoint value confirms if we have found our element.",
      "narration": "We compare the value at our midpoint, 44, with our target value, 44. Since they match exactly, we have successfully located our element at index 3.",
      "visual_state": {"pointers": {"mid": 3}, "highlight": [3], "notes": "Target 44 found at index 3"}
    },
    {
      "id": 3,
      "title": "Search Conclusion",
      "concept": "Termination",
      "algorithm_step": "step_4",
      "why": "Returning the found index concludes the algorithm efficiently.",
      "narration": "Binary search is incredibly efficient because it found our target in just one comparison. The search is now complete, and we return index 3 as the result.",
      "visual_state": {"pointers": {}, "highlight": [3], "notes": "Search finished, element confirmed"}
    }
  ]
}

def create_plot(frame_data):
    fig = plt.figure(figsize=(12.8, 7.2), dpi=100)
    fig.patch.set_facecolor('#101418')
    ax = fig.add_subplot(111)
    ax.set_facecolor('#101418')
    
    # Title and metadata
    ax.text(0.05, 0.92, frame_data.get("title", ""), color="white", fontsize=24, fontweight='bold', transform=ax.transAxes)
    ax.text(0.05, 0.85, frame_data.get("narration", ""), color="#cbd5e1", fontsize=14, transform=ax.transAxes, wrap=True)
    
    # Array Visualization
    vs = frame_data.get("visual_state", {})
    highlight = vs.get("highlight", [])
    pointers = vs.get("pointers", {})
    
    for i, val in enumerate(arr):
        color = '#334155'
        if i in highlight: color = '#5eead4'
        
        rect = plt.Rectangle((i*1.2 - 4.5, -0.5), 1, 1, color=color, alpha=0.8)
        ax.add_patch(rect)
        ax.text(i*1.2 - 4, 0, str(val), color="white", ha='center', va='center', fontsize=16)
        
        # Pointers
        if i == pointers.get("left"): ax.text(i*1.2 - 4, -1.2, "L", color="#7dd3fc", ha='center', fontweight='bold', fontsize=14)
        if i == pointers.get("right"): ax.text(i*1.2 - 4, -1.2, "R", color="#fb7185", ha='center', fontweight='bold', fontsize=14)
        if i == pointers.get("mid"): ax.text(i*1.2 - 4, 1.2, "MID", color="#fbbf24", ha='center', fontweight='bold', fontsize=14)

    ax.set_xlim(-6, 6)
    ax.set_ylim(-3, 3)
    ax.axis('off')
    
    # Footer Notes
    ax.text(0.05, 0.1, vs.get("notes", ""), color="#fbbf24", fontsize=12, transform=ax.transAxes)
    
    return fig

metadata_list = []
for i, frame in enumerate(storyboard["frames"]):
    fig = create_plot(frame)
    fname = f"frames/frame_{i+1:03d}.png"
    plt.savefig(fname, facecolor='#101418')
    plt.close()
    
    meta = frame.copy()
    meta["frame"] = fname
    metadata_list.append(meta)

with open("frames/narration.json", "w") as f:
    json.dump(metadata_list, f, indent=2)