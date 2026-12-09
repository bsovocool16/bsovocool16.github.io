"""Claim 25: max Nash welfare split vs best EFX split for the sample estate (all 3^7 splits)."""
import json, itertools, math, os
d = json.load(open(os.path.join(os.path.dirname(__file__), "estate_example.json")))
P = d["parties"]; I = [i["name"] for i in d["items"]]; V = d["valuations"]
def efx(a):
    for p in range(3):
        own = sum(V[P[p]][x] for x in a[p])
        for q in range(3):
            if p != q and any(own < sum(V[P[p]][y] for y in a[q] if y != x) for x in a[q]):
                return False
    return True
best = bestE = (0, None, None)
for asg in itertools.product(range(3), repeat=len(I)):
    a = [[I[j] for j in range(len(I)) if asg[j] == k] for k in range(3)]
    vals = [sum(V[P[k]][x] for x in a[k]) for k in range(3)]
    prod = math.prod(vals)
    if prod > best[0]: best = (prod, a, vals)
    if prod > bestE[0] and efx(a): bestE = (prod, a, vals)
print("max Nash welfare:", best[2], best[1])
print("best EFX:        ", bestE[2], bestE[1])
print("EFX keeps %.1f%% of max Nash welfare" % (100 * (bestE[0] / best[0]) ** (1 / 3)))
