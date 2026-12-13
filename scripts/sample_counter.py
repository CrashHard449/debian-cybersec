#!/usr/bin/env python3
import time

print("Starting sample live stream...")
for i in range(1, 6):
    print(f"[{i}/5] Working on task step {i}...")
    time.sleep(1)

answer = input("Type a note (or press Enter): ").strip()
if answer:
    print(f"Received input: {answer}")
print("Done!")
