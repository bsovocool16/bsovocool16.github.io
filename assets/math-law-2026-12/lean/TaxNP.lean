/-
  TaxNP.lean — year-end straddle planning with an expiring capital loss carryover
  is (strongly) NP-hard.

  Core Lean 4 only (no Mathlib). Check with:  lean TaxNP.lean

  Legal model (deliberately simplified; see the accompanying note):
  * A corporation holds GAIN positions (unrecognized gain `gain i`) and LOSS LEGS
    (realized loss, forced to close at year end, e.g. expiring options).
  * Each loss leg lists the gain positions that are offsetting positions to it
    (IRC §1092(c)).
  * IRC §1092(a)(1)(A): a loss is taken into account only to the extent it exceeds
    the unrecognized gain in offsetting positions still open at year end.
    (Literal reading: each loss is compared with all open offsetting gain.
    The reduction below uses gains so large that the alternative "no double
    counting" reading gives the same answers; checked by brute force in check.py.)
  * The taxpayer chooses which gain positions to close (`close i = true`).
  * The corporation has an expiring capital loss carryover `carryover`
    (IRC §1212(a)(1)(B): 5-year carryforward; §1211(a): capital losses only offset
    capital gains). A CLEAN plan recognizes net capital gain exactly equal to the
    carryover: the expiring loss is fully used and no current tax is due.

  Main results
  * `ss_correct`     : SUBSET-SUM  ≤  CLEAN-PLAN even with no straddles (weak NP-hardness).
  * `reduce_correct` : EXACT-k-SUBGRAPH (contains CLIQUE, take K = k(k-1)/2 on a simple
                       graph)  ≤  CLEAN-PLAN, with all dollar amounts ≤ |E| + K + 1,
                       i.e. polynomially bounded. Hence CLEAN-PLAN is strongly NP-hard:
                       no pseudo-polynomial (dynamic-programming-in-dollars) algorithm
                       unless P = NP.
  Not formalized here: that the reduction runs in polynomial time (it is a direct
  construction) and the NP-completeness of CLIQUE (Karp 1972).
-/

namespace TaxNP

/-- `sumTo m f = f 0 + f 1 + ... + f (m-1)`. -/
def sumTo : Nat → (Nat → Nat) → Nat
  | 0, _ => 0
  | m + 1, f => sumTo m f + f m

/-- A year-end planning instance. Gain positions are `0 .. n-1`. -/
structure TaxInstance where
  n : Nat
  gain : Nat → Nat
  /-- each loss leg: (realized loss, offsetting gain positions) -/
  losses : List (Nat × List Nat)
  carryover : Int

/-- Unrecognized gain in the listed offsetting positions that stay open. -/
def openGain (I : TaxInstance) (c : Nat → Bool) : List Nat → Nat
  | [] => 0
  | i :: is => (if c i then 0 else I.gain i) + openGain I c is

/-- §1092(a)(1)(A): recognized loss = max(0, loss − open offsetting gain).
    (Truncated natural-number subtraction is exactly `max 0 _`.) -/
def recLoss (I : TaxInstance) (c : Nat → Bool) (l : Nat × List Nat) : Nat :=
  l.1 - openGain I c l.2

def totalRecLoss (I : TaxInstance) (c : Nat → Bool) : List (Nat × List Nat) → Nat
  | [] => 0
  | l :: ls => recLoss I c l + totalRecLoss I c ls

/-- Gain recognized by closing the chosen gain positions. -/
def closedGain (I : TaxInstance) (c : Nat → Bool) : Nat :=
  sumTo I.n (fun i => if c i then I.gain i else 0)

/-- Net capital gain recognized for the year under plan `c`. -/
def net (I : TaxInstance) (c : Nat → Bool) : Int :=
  (closedGain I c : Int) - (totalRecLoss I c I.losses : Int)

/-- A clean plan: net capital gain exactly absorbs the expiring carryover. -/
def CleanPlanExists (I : TaxInstance) : Prop :=
  ∃ c : Nat → Bool, net I c = I.carryover

/-! ## Weak hardness: SUBSET-SUM, no straddles needed -/

def ssInstance (n : Nat) (a : Nat → Nat) (t : Nat) : TaxInstance :=
  { n := n, gain := a, losses := [], carryover := (t : Int) }

theorem ss_correct (n : Nat) (a : Nat → Nat) (t : Nat) :
    (∃ S : Nat → Bool, sumTo n (fun i => if S i then a i else 0) = t) ↔
      CleanPlanExists (ssInstance n a t) := by
  constructor
  · rintro ⟨S, hS⟩
    refine ⟨S, ?_⟩
    show ((sumTo n (fun i => if S i then a i else 0) : Nat) : Int) - ((0 : Nat) : Int) = (t : Int)
    rw [hS]
    omega
  · rintro ⟨c, hc⟩
    refine ⟨c, ?_⟩
    have h : ((sumTo n (fun i => if c i then a i else 0) : Nat) : Int) - ((0 : Nat) : Int)
        = (t : Int) := hc
    omega

/-! ## Strong hardness: EXACT-k-SUBGRAPH / CLIQUE, using the straddle rule -/

/-- Number of selected vertices among `0 .. n-1`. -/
def countSel (n : Nat) (S : Nat → Bool) : Nat :=
  sumTo n (fun i => if S i then 1 else 0)

/-- Number of edges with both endpoints selected. -/
def countEdges (S : Nat → Bool) : List (Nat × Nat) → Nat
  | [] => 0
  | e :: es => (if S e.1 && S e.2 then 1 else 0) + countEdges S es

/-- Source problem: is there a vertex set of size exactly `k` spanning exactly `K` edges?
    With `K = k*(k-1)/2` on a simple graph this is CLIQUE. -/
def KSub (n : Nat) (edges : List (Nat × Nat)) (k K : Nat) : Prop :=
  ∃ S : Nat → Bool, countSel n S = k ∧ countEdges S edges = K

/-- Each edge {u,w} becomes a loss leg of $1 offsetting gain positions u and w
    (e.g. one short position hedging two long positions). -/
def edgeLeg (e : Nat × Nat) : Nat × List Nat := (1, [e.1, e.2])

/-- Every vertex becomes a gain position with unrecognized gain `B = |E| + K + 1`. -/
def reduceB (edges : List (Nat × Nat)) (K : Nat) : Nat := edges.length + K + 1

def reduce (n : Nat) (edges : List (Nat × Nat)) (k K : Nat) : TaxInstance :=
  { n := n
    gain := fun _ => reduceB edges K
    losses := edges.map edgeLeg
    carryover := ((reduceB edges K * k : Nat) : Int) - (K : Int) }

theorem sumTo_scale (c : Nat → Bool) (B : Nat) : ∀ m,
    sumTo m (fun i => if c i then B else 0) = B * sumTo m (fun i => if c i then 1 else 0)
  | 0 => by simp [sumTo]
  | m + 1 => by
    simp only [sumTo]
    rw [sumTo_scale c B m, Nat.mul_add]
    cases c m <;> simp

theorem recLoss_edgeLeg (I : TaxInstance) (c : Nat → Bool) (B : Nat)
    (hg : ∀ i, I.gain i = B) (hB : 1 ≤ B) (e : Nat × Nat) :
    recLoss I c (edgeLeg e) = if c e.1 && c e.2 then 1 else 0 := by
  simp only [recLoss, edgeLeg, openGain, hg]
  cases c e.1 <;> cases c e.2 <;> simp <;> omega

theorem totalRecLoss_edges (I : TaxInstance) (c : Nat → Bool) (B : Nat)
    (hg : ∀ i, I.gain i = B) (hB : 1 ≤ B) : ∀ es : List (Nat × Nat),
    totalRecLoss I c (es.map edgeLeg) = countEdges c es
  | [] => rfl
  | e :: es => by
    simp only [List.map_cons, totalRecLoss, countEdges]
    rw [totalRecLoss_edges I c B hg hB es, recLoss_edgeLeg I c B hg hB e]

theorem countEdges_le (c : Nat → Bool) : ∀ es : List (Nat × Nat),
    countEdges c es ≤ es.length
  | [] => Nat.le_refl 0
  | e :: es => by
    have ih := countEdges_le c es
    simp only [countEdges, List.length_cons]
    split <;> omega

/-- The arithmetic heart: with `B > |E|` and `B > K`, the equation
    `B·t − m = B·k − K` (with `m ≤ |E|`) forces `t = k` and `m = K`. -/
theorem arith (B t k m K E : Nat) (hB : B = E + K + 1) (hm : m ≤ E)
    (h : ((B * t : Nat) : Int) - (m : Int) = ((B * k : Nat) : Int) - (K : Int)) :
    t = k ∧ m = K := by
  rcases Nat.lt_trichotomy t k with hlt | heq | hgt
  · exfalso
    obtain ⟨d, rfl⟩ : ∃ d, k = t + d + 1 := ⟨k - t - 1, by omega⟩
    have e : B * (t + d + 1) = B * t + B * d + B := by
      rw [Nat.mul_add, Nat.mul_add, Nat.mul_one]
    rw [e] at h
    generalize B * t = X at h
    generalize B * d = Y at h
    omega
  · refine ⟨heq, ?_⟩
    rw [heq] at h
    generalize B * k = X at h
    omega
  · exfalso
    obtain ⟨d, rfl⟩ : ∃ d, t = k + d + 1 := ⟨t - k - 1, by omega⟩
    have e : B * (k + d + 1) = B * k + B * d + B := by
      rw [Nat.mul_add, Nat.mul_add, Nat.mul_one]
    rw [e] at h
    generalize B * k = X at h
    generalize B * d = Y at h
    omega

/-- **Main theorem.** A k-vertex subgraph with exactly K edges exists iff the
    constructed taxpayer has a clean year-end plan. -/
theorem reduce_correct (n : Nat) (edges : List (Nat × Nat)) (k K : Nat) :
    KSub n edges k K ↔ CleanPlanExists (reduce n edges k K) := by
  have hB : 1 ≤ reduceB edges K := by unfold reduceB; omega
  have key : ∀ c, net (reduce n edges k K) c =
      ((reduceB edges K * countSel n c : Nat) : Int) - ((countEdges c edges : Nat) : Int) := by
    intro c
    have h1 : closedGain (reduce n edges k K) c = reduceB edges K * countSel n c :=
      sumTo_scale c (reduceB edges K) n
    have h2 : totalRecLoss (reduce n edges k K) c (reduce n edges k K).losses
        = countEdges c edges :=
      totalRecLoss_edges (reduce n edges k K) c (reduceB edges K) (fun _ => rfl) hB edges
    unfold net
    rw [h1, h2]
  constructor
  · rintro ⟨S, hS, hE⟩
    refine ⟨S, ?_⟩
    show _ = ((reduceB edges K * k : Nat) : Int) - (K : Int)
    rw [key, hS, hE]
  · rintro ⟨c, hc⟩
    rw [key] at hc
    have hm := countEdges_le c edges
    obtain ⟨h1, h2⟩ :=
      arith (reduceB edges K) (countSel n c) k (countEdges c edges) K edges.length rfl hm hc
    exact ⟨c, h1, h2⟩

/-- Corollary in CLIQUE form. -/
theorem clique_correct (n : Nat) (edges : List (Nat × Nat)) (k : Nat) :
    KSub n edges k (k * (k - 1) / 2) ↔ CleanPlanExists (reduce n edges k (k * (k - 1) / 2)) :=
  reduce_correct n edges k (k * (k - 1) / 2)

/-! ## Tractability without a cap: the objective is submodular

Plans are sets of closed gain positions, written as `Nat → Bool`. Union and
intersection of plans are pointwise `||` and `&&`.

`net_submodular` proves that net recognized capital gain is submodular in the
set of closed positions under the literal reading of §1092(a)(1)(A).
Minimizing it (equivalently, maximizing recognized net loss) is therefore an
instance of submodular function minimization. Known algorithms
(Grötschel–Lovász–Schrijver 1981; Iwata–Fleischer–Fujishige 2001; Schrijver 2000)
solve that in strongly polynomial time. The algorithm itself is NOT formalized here.

`minimizers_lattice` gives a consequence that planners can use directly: the
union and the intersection of two optimal plans are both optimal. So there is
a smallest and a largest optimal set of positions to close.
-/

/-- Pointwise modularity of "gain recognized if closed". -/
theorem ite_closed_modular (a b : Bool) (g : Nat) :
    (if a then g else 0) + (if b then g else 0)
      = (if (a || b) then g else 0) + (if (a && b) then g else 0) := by
  cases a <;> cases b <;> simp

/-- Pointwise modularity of "gain still open if not closed". -/
theorem ite_open_modular (a b : Bool) (g : Nat) :
    (if a then 0 else g) + (if b then 0 else g)
      = (if (a || b) then 0 else g) + (if (a && b) then 0 else g) := by
  cases a <;> cases b <;> simp

theorem sumTo_modular (A B : Nat → Bool) (g : Nat → Nat) : ∀ m,
    sumTo m (fun i => if A i then g i else 0) + sumTo m (fun i => if B i then g i else 0)
      = sumTo m (fun i => if (A i || B i) then g i else 0)
        + sumTo m (fun i => if (A i && B i) then g i else 0)
  | 0 => rfl
  | m + 1 => by
    have ih := sumTo_modular A B g m
    have hp := ite_closed_modular (A m) (B m) (g m)
    simp only [sumTo]
    omega

theorem closedGain_modular (I : TaxInstance) (A B : Nat → Bool) :
    closedGain I A + closedGain I B
      = closedGain I (fun i => A i || B i) + closedGain I (fun i => A i && B i) :=
  sumTo_modular A B I.gain I.n

theorem openGain_modular (I : TaxInstance) (A B : Nat → Bool) : ∀ ns : List Nat,
    openGain I A ns + openGain I B ns
      = openGain I (fun i => A i || B i) ns + openGain I (fun i => A i && B i) ns
  | [] => rfl
  | i :: is => by
    have ih := openGain_modular I A B is
    have hp := ite_open_modular (A i) (B i) (I.gain i)
    simp only [openGain]
    omega

/-- Closing more positions leaves less open gain. -/
theorem openGain_anti (I : TaxInstance) (C D : Nat → Bool)
    (h : ∀ i, C i = true → D i = true) : ∀ ns : List Nat,
    openGain I D ns ≤ openGain I C ns
  | [] => Nat.le_refl 0
  | i :: is => by
    have ih := openGain_anti I C D h is
    have hi := h i
    simp only [openGain]
    revert hi
    cases C i <;> cases D i <;> simp <;> omega

/-- Each loss leg's recognized loss is supermodular in the plan:
    `x ↦ max(0, v − x)` is convex and open gain is modular. -/
theorem recLoss_super (I : TaxInstance) (A B : Nat → Bool) (l : Nat × List Nat) :
    recLoss I A l + recLoss I B l
      ≤ recLoss I (fun i => A i || B i) l + recLoss I (fun i => A i && B i) l := by
  unfold recLoss
  have hm := openGain_modular I A B l.2
  have h1 := openGain_anti I A (fun i => A i || B i) (by intro i h; simp [h]) l.2
  have h2 := openGain_anti I B (fun i => A i || B i) (by intro i h; simp [h]) l.2
  have h3 := openGain_anti I (fun i => A i && B i) A
    (by intro i h; simp at h; exact h.1) l.2
  have h4 := openGain_anti I (fun i => A i && B i) B
    (by intro i h; simp at h; exact h.2) l.2
  omega

theorem totalRecLoss_super (I : TaxInstance) (A B : Nat → Bool) : ∀ ls : List (Nat × List Nat),
    totalRecLoss I A ls + totalRecLoss I B ls
      ≤ totalRecLoss I (fun i => A i || B i) ls + totalRecLoss I (fun i => A i && B i) ls
  | [] => Nat.le_refl 0
  | l :: ls => by
    have ih := totalRecLoss_super I A B ls
    have hl := recLoss_super I A B l
    simp only [totalRecLoss]
    omega

/-- **Submodularity** of net recognized capital gain in the set of closed positions. -/
theorem net_submodular (I : TaxInstance) (A B : Nat → Bool) :
    net I (fun i => A i || B i) + net I (fun i => A i && B i) ≤ net I A + net I B := by
  have h1 := closedGain_modular I A B
  have h2 := totalRecLoss_super I A B I.losses
  unfold net
  omega

/-- Optimal (net-gain-minimizing) plans are closed under union and intersection. -/
theorem minimizers_lattice (I : TaxInstance) (A B : Nat → Bool)
    (hA : ∀ c, net I A ≤ net I c) (hB : ∀ c, net I B ≤ net I c) :
    (∀ c, net I (fun i => A i || B i) ≤ net I c) ∧
      (∀ c, net I (fun i => A i && B i) ≤ net I c) := by
  have hs := net_submodular I A B
  have hAu := hA (fun i => A i || B i)
  have hAi := hA (fun i => A i && B i)
  have hBu := hB (fun i => A i || B i)
  have hBi := hB (fun i => A i && B i)
  constructor
  · intro c
    have := hB c
    omega
  · intro c
    have := hA c
    omega

end TaxNP
