import h5py

count = 0
with h5py.File("ptrac.h5", "r") as f:
    collisions = f["/ptrack/Collision"]
    for start in range(0, len(collisions), 100_000):
        rows = collisions[start:start + 100_000]
        hits = ((rows["cell_id"] == 9701) &
                (rows["zaid"] == 2003) &
                (rows["reaction_type"] == 101))
        count += int(hits.sum())

print(f"Detection events: {count}")
