/-
  Two-party EFX keeps half the Nash product.

  Setting: a list of items `xs` (item ids, duplicates allowed), two additive valuations
  `f1 f2 : Nat → Nat` (natural-number values; any rational instance rescales to this).
  An allocation is a `List Bool` aligned with `xs`: bit `true` = party 1, `false` = party 2.

  Main theorem (`two_party_efx_half_nash`): for EVERY allocation X there is a complete EFX
  allocation S with  v1(X₁)·v2(X₂) ≤ 2 · v1(S₁)·v2(S₂).
  Taking X to maximise the Nash product, EFX keeps at least 1/2 of the maximum product,
  i.e. at least 1/√2 of the maximum Nash welfare (geometric mean).

  Tightness (`tight_instance`): an explicit 4-item instance where every EFX allocation has
  product at most 0.502 of the maximum.

  EFX here is the strong form ("EFX₀"): envy must vanish after removing ANY item of the
  envied bundle, including items the envier values at zero.

  Lean 4 core only (no Mathlib).
-/
namespace EFXNash

/-- Value, under `f`, of the items whose bit equals `b`. -/
def val (f : Nat → Nat) : List Nat → List Bool → Bool → Nat
  | x :: xs, s :: ss, b => (if s = b then f x else 0) + val f xs ss b
  | _, _, _ => 0

/-- Total value of all items. -/
def tot (f : Nat → Nat) : List Nat → Nat
  | [] => 0
  | x :: xs => f x + tot f xs

/-- The holder of side `b` does not envy side `!b` after removing any one item of it. -/
def efxSide (f : Nat → Nat) (xs : List Nat) (ss : List Bool) (b : Bool) : Prop :=
  ∀ (i x : Nat), xs[i]? = some x → ss[i]? = some (!b) →
    val f xs ss (!b) ≤ val f xs ss b + f x

/-! ### Basic lemmas about `val` -/

theorem val_split (f : Nat → Nat) :
    ∀ (xs : List Nat) (ss : List Bool), ss.length = xs.length →
      val f xs ss true + val f xs ss false = tot f xs
  | [], [], _ => by simp [val, tot]
  | x :: xs, s :: ss, h => by
      have ih := val_split f xs ss (by simpa using h)
      cases s <;> simp [val, tot] <;> omega
  | [], _ :: _, h => by simp at h
  | _ :: _, [], h => by simp at h

theorem val_le_tot (f : Nat → Nat) :
    ∀ (xs : List Nat) (ss : List Bool) (b : Bool), val f xs ss b ≤ tot f xs
  | [], _, _ => by simp [val, tot]
  | _ :: _, [], _ => by simp [val, tot]
  | x :: xs, s :: ss, b => by
      have ih := val_le_tot f xs ss b
      simp only [val, tot]
      split <;> omega

theorem val_count_le :
    ∀ (xs : List Nat) (ss : List Bool) (b : Bool), val (fun _ => 1) xs ss b ≤ xs.length
  | [], _, _ => by simp [val]
  | _ :: _, [], _ => by simp [val]
  | x :: xs, s :: ss, b => by
      have ih := val_count_le xs ss b
      simp only [val, List.length_cons]
      split <;> omega

theorem val_map_not (f : Nat → Nat) :
    ∀ (xs : List Nat) (ss : List Bool) (b : Bool),
      val f xs (ss.map (fun t => !t)) b = val f xs ss (!b)
  | [], _, _ => by simp [val]
  | _ :: _, [], _ => by simp [val]
  | x :: xs, s :: ss, b => by
      have ih := val_map_not f xs ss b
      cases s <;> cases b <;> simp_all [val]

/-- Moving item `i` from side `!b` to side `b`. -/
theorem val_set (f : Nat → Nat) (b : Bool) :
    ∀ (xs : List Nat) (ss : List Bool) (i x : Nat),
      xs[i]? = some x → ss[i]? = some (!b) →
      val f xs (ss.set i b) b = val f xs ss b + f x ∧
      val f xs (ss.set i b) (!b) + f x = val f xs ss (!b)
  | [], _, i, x, hx, _ => by simp at hx
  | _ :: _, [], i, x, _, hs => by simp at hs
  | y :: xs, s :: ss, 0, x, hx, hs => by
      simp at hx hs
      subst hx; subst hs
      cases b <;> simp [val] <;> omega
  | y :: xs, s :: ss, i + 1, x, hx, hs => by
      simp at hx hs
      have ih := val_set f b xs ss i x hx hs
      simp only [List.set_cons_succ, val]
      omega

theorem length_set_eq (ss : List Bool) (i : Nat) (b : Bool) : (ss.set i b).length = ss.length := by
  simp

/-! ### Enumerating allocations and taking a maximum -/

def allBits : Nat → List (List Bool)
  | 0 => [[]]
  | n + 1 => (allBits n).map (true :: ·) ++ (allBits n).map (false :: ·)

theorem mem_allBits : ∀ (n : Nat) (ss : List Bool), ss.length = n → ss ∈ allBits n
  | 0, [], _ => by simp [allBits]
  | 0, _ :: _, h => by simp at h
  | n + 1, [], h => by simp at h
  | n + 1, s :: ss, h => by
      have ih := mem_allBits n ss (by simpa using h)
      cases s <;> simp [allBits, ih]

theorem length_of_mem_allBits : ∀ (n : Nat) (ss : List Bool), ss ∈ allBits n → ss.length = n
  | 0, ss, h => by simp [allBits] at h; simp [h]
  | n + 1, ss, h => by
      simp only [allBits, List.mem_append, List.mem_map] at h
      rcases h with ⟨t, ht, rfl⟩ | ⟨t, ht, rfl⟩ <;>
        simp [length_of_mem_allBits n t ht]

theorem exists_max {β : Type} (k : β → Nat) :
    ∀ (l : List β), l ≠ [] → ∃ a, a ∈ l ∧ ∀ c, c ∈ l → k c ≤ k a
  | [], h => absurd rfl h
  | [a], _ => ⟨a, by simp, by intro c hc; simp at hc; subst hc; exact Nat.le_refl _⟩
  | a :: b :: l, _ => by
      obtain ⟨m, hm, hmax⟩ := exists_max k (b :: l) (by simp)
      by_cases hle : k a ≤ k m
      · refine ⟨m, List.mem_cons_of_mem _ hm, ?_⟩
        intro c hc
        cases hc with
        | head => exact hle
        | tail _ h => exact hmax c h
      · refine ⟨a, by simp, ?_⟩
        intro c hc
        cases hc with
        | head => exact Nat.le_refl _
        | tail _ h => have := hmax c h; omega

/-! ### The cutter's partition: max-min, ties broken by size of the poorer side -/

section Cut
variable (f : Nat → Nat) (xs : List Nat)

def minv (ss : List Bool) : Nat := min (val f xs ss true) (val f xs ss false)

/-- Number of items on the strictly poorer side (0 if the sides tie). -/
def poorCnt (ss : List Bool) : Nat :=
  if val f xs ss true < val f xs ss false then val (fun _ => 1) xs ss true
  else if val f xs ss false < val f xs ss true then val (fun _ => 1) xs ss false
  else 0

def key (ss : List Bool) : Nat := minv f xs ss * (xs.length + 1) + poorCnt f xs ss

theorem poorCnt_le (ss : List Bool) : poorCnt f xs ss ≤ xs.length := by
  unfold poorCnt
  have h1 := val_count_le xs ss true
  have h2 := val_count_le xs ss false
  split
  · exact h1
  · split
    · exact h2
    · exact Nat.zero_le _

theorem key_lt_of_minv_lt (ss tt : List Bool) (h : minv f xs ss < minv f xs tt) :
    key f xs ss < key f xs tt := by
  unfold key
  have hp := poorCnt_le f xs ss
  have hm : (minv f xs ss + 1) * (xs.length + 1) ≤ minv f xs tt * (xs.length + 1) :=
    Nat.mul_le_mul_right _ h
  have hs : (minv f xs ss + 1) * (xs.length + 1)
      = minv f xs ss * (xs.length + 1) + (xs.length + 1) := Nat.succ_mul _ _
  generalize minv f xs ss * (xs.length + 1) = A at *
  generalize minv f xs tt * (xs.length + 1) = B at *
  generalize (minv f xs ss + 1) * (xs.length + 1) = C at *
  omega

theorem key_lt_of_poorCnt_lt (ss tt : List Bool) (h1 : minv f xs ss = minv f xs tt)
    (h2 : poorCnt f xs ss < poorCnt f xs tt) : key f xs ss < key f xs tt := by
  unfold key
  rw [h1]
  omega

/-- If `ss` has maximal key, the holder of side `b` is EFX towards side `!b`. -/
theorem efx_of_max (ss : List Bool) (hlen : ss.length = xs.length)
    (hmax : ∀ tt, tt.length = xs.length → key f xs tt ≤ key f xs ss) (b : Bool) :
    efxSide f xs ss b := by
  intro i x hx hs
  apply Classical.byContradiction
  intro hviol
  have hv : val f xs ss b + f x < val f xs ss (!b) := Nat.lt_of_not_le hviol
  have ⟨h1, h2⟩ := val_set f b xs ss i x hx hs
  have ⟨c1, c2⟩ := val_set (fun _ => 1) b xs ss i x hx hs
  have hlt : key f xs ss < key f xs (ss.set i b) := by
    cases b with
    | true =>
      simp only [Bool.not_true] at hv h1 h2 c1 c2
      by_cases hf : f x = 0
      · apply key_lt_of_poorCnt_lt
        · simp only [minv]; omega
        · simp only [poorCnt]
          repeat (first | omega | split)
      · apply key_lt_of_minv_lt
        simp only [minv]; omega
    | false =>
      simp only [Bool.not_false] at hv h1 h2 c1 c2
      by_cases hf : f x = 0
      · apply key_lt_of_poorCnt_lt
        · simp only [minv]; omega
        · simp only [poorCnt]
          repeat (first | omega | split)
      · apply key_lt_of_minv_lt
        simp only [minv]; omega
  have := hmax (ss.set i b) (by simp [hlen])
  omega

theorem cut_exists :
    ∃ ss : List Bool, ss.length = xs.length ∧ efxSide f xs ss true ∧ efxSide f xs ss false ∧
      ∀ tt : List Bool, tt.length = xs.length → minv f xs tt ≤ minv f xs ss := by
  have hne : allBits xs.length ≠ [] :=
    List.ne_nil_of_mem (mem_allBits _ (List.replicate xs.length true) (by simp))
  obtain ⟨ss, hmem, hmax⟩ := exists_max (key f xs) (allBits xs.length) hne
  have hlen := length_of_mem_allBits _ ss hmem
  have hmax' : ∀ tt, tt.length = xs.length → key f xs tt ≤ key f xs ss :=
    fun tt hl => hmax tt (mem_allBits _ tt hl)
  refine ⟨ss, hlen, efx_of_max f xs ss hlen hmax' true, efx_of_max f xs ss hlen hmax' false, ?_⟩
  intro tt hl
  apply Classical.byContradiction
  intro h
  have := key_lt_of_minv_lt f xs ss tt (Nat.lt_of_not_le h)
  have := hmax' tt hl
  omega

end Cut

/-! ### Cut and choose -/

theorem efxSide_of_noenvy (f : Nat → Nat) (xs : List Nat) (ss : List Bool) (b : Bool)
    (h : val f xs ss (!b) ≤ val f xs ss b) : efxSide f xs ss b := by
  intro i x _ _
  exact Nat.le_trans h (Nat.le_add_right _ _)

theorem efxSide_map_not (f : Nat → Nat) (xs : List Nat) (ss : List Bool) (b : Bool)
    (h : efxSide f xs ss (!b)) : efxSide f xs (ss.map (fun t => !t)) b := by
  intro i x hx hs
  rw [List.getElem?_map] at hs
  cases hsi : ss[i]? with
  | none => rw [hsi] at hs; simp at hs
  | some a =>
    rw [hsi] at hs
    simp only [Option.map_some, Option.some.injEq] at hs
    have ha : a = b := by cases a <;> cases b <;> simp_all
    have := h i x hx (by rw [hsi, ha]; cases b <;> rfl)
    rw [val_map_not, val_map_not]
    cases b <;> simp_all

theorem cut_choose (fc fh : Nat → Nat) (xs : List Nat) (X : List Bool)
    (hX : X.length = xs.length) (c : Bool)
    (henvy : val fc xs X (!c) ≤ val fc xs X c) :
    ∃ S : List Bool, S.length = xs.length ∧ efxSide fh xs S c ∧ efxSide fc xs S (!c) ∧
      val fh xs X c ≤ 2 * val fh xs S c ∧ val fc xs X (!c) ≤ val fc xs S (!c) := by
  obtain ⟨ss, hl, e1, e2, hmm⟩ := cut_exists fc xs
  have hXm := hmm X hX
  have hsplitX := val_split fh xs X hX
  have hsplitS := val_split fh xs ss hl
  -- the cutter's reference value is the min side of X
  have hminX : minv fc xs X = val fc xs X (!c) := by
    cases c <;> simp only [minv, Bool.not_true, Bool.not_false] at * <;> omega
  by_cases hch : val fh xs ss (!c) ≤ val fh xs ss c
  · refine ⟨ss, hl, efxSide_of_noenvy fh xs ss c hch, ?_, ?_, ?_⟩
    · cases c
      · exact e1
      · exact e2
    · cases c <;> simp only [Bool.not_true, Bool.not_false] at * <;> omega
    · have : minv fc xs ss ≤ val fc xs ss (!c) := by
        cases c <;> simp only [minv, Bool.not_true, Bool.not_false] <;> omega
      omega
  · refine ⟨ss.map (fun t => !t), by simp [hl], ?_, ?_, ?_, ?_⟩
    · apply efxSide_of_noenvy
      rw [val_map_not, val_map_not]
      cases c <;> simp only [Bool.not_true, Bool.not_false, Bool.not_not] at * <;> omega
    · apply efxSide_map_not
      cases c
      · exact e2
      · exact e1
    · rw [val_map_not]
      cases c <;> simp only [Bool.not_true, Bool.not_false] at * <;> omega
    · rw [val_map_not]
      have : minv fc xs ss ≤ val fc xs ss c := by
        cases c <;> simp only [minv] <;> omega
      cases c <;> simp only [Bool.not_true, Bool.not_false, Bool.not_not] at * <;> omega

/-! ### Main theorem -/

theorem two_party_efx_half_nash (f1 f2 : Nat → Nat) (xs : List Nat) (X : List Bool)
    (hX : X.length = xs.length) :
    ∃ S : List Bool, S.length = xs.length ∧
      efxSide f1 xs S true ∧ efxSide f2 xs S false ∧
      val f1 xs X true * val f2 xs X false ≤ 2 * (val f1 xs S true * val f2 xs S false) := by
  by_cases hA : val f1 xs X false ≤ val f1 xs X true ∧ val f2 xs X true ≤ val f2 xs X false
  · -- nobody envies: X itself is EFX
    refine ⟨X, hX, efxSide_of_noenvy f1 xs X true hA.1, efxSide_of_noenvy f2 xs X false hA.2, ?_⟩
    rw [Nat.two_mul]
    exact Nat.le_add_right _ _
  · by_cases hB : val f2 xs X true ≤ val f2 xs X false
    · -- party 1 envies: party 1 cuts, party 2 chooses
      have h1 : val f1 xs X true ≤ val f1 xs X false := by
        apply Classical.byContradiction; intro h; exact hA ⟨by omega, hB⟩
      obtain ⟨S, hl, eh, ec, bh, bc⟩ := cut_choose f1 f2 xs X hX false h1
      refine ⟨S, hl, ec, eh, ?_⟩
      have := Nat.mul_le_mul bc bh
      -- this : v1X * v2X ≤ v1S * (2 * v2S)
      calc val f1 xs X true * val f2 xs X false
          ≤ val f1 xs S true * (2 * val f2 xs S false) := this
        _ = 2 * (val f1 xs S true * val f2 xs S false) := Nat.mul_left_comm _ _ _
    · -- party 2 envies: party 2 cuts, party 1 chooses
      have h2 : val f2 xs X false ≤ val f2 xs X true := by omega
      obtain ⟨S, hl, eh, ec, bh, bc⟩ := cut_choose f2 f1 xs X hX true h2
      refine ⟨S, hl, eh, ec, ?_⟩
      have := Nat.mul_le_mul bh bc
      calc val f1 xs X true * val f2 xs X false
          ≤ (2 * val f1 xs S true) * val f2 xs S false := this
        _ = 2 * (val f1 xs S true * val f2 xs S false) := Nat.mul_assoc _ _ _

/-! ### Tightness: an explicit instance (ε = 1/1000, scaled by 10⁹)

Items a, b, c, d (ids 0..3).  Party 1 values b at 1, c at 1+ε², d at ε, a at ε³.
Party 2 values c at 1, d at 1-ε-ε², a at ε, b at ε³.  The maximum Nash product is
1·(2-ε²) (party 1 takes b alone); every EFX allocation has product at most (1+ε)².
Ratio (1+ε)²/(2-ε²) ≈ 0.50100 here, → 1/2 as ε → 0. -/

def tf1 : Nat → Nat
  | 0 => 1 | 1 => 1000000000 | 2 => 1000001000 | 3 => 1000000 | _ => 0
def tf2 : Nat → Nat
  | 0 => 1000000 | 1 => 1 | 2 => 1000000000 | 3 => 998999000 | _ => 0
def txs : List Nat := [0, 1, 2, 3]
/-- Party 1 takes b only. -/
def tX : List Bool := [false, true, false, false]

/-- Decidable version of `efxSide`. -/
def efxB (f : Nat → Nat) (xs : List Nat) (ss : List Bool) (b : Bool) : Bool :=
  (List.range xs.length).all fun i =>
    match xs[i]?, ss[i]? with
    | some x, some s => s != !b || decide (val f xs ss (!b) ≤ val f xs ss b + f x)
    | _, _ => true

theorem efxB_of_efxSide (f : Nat → Nat) (xs : List Nat) (ss : List Bool) (b : Bool)
    (h : efxSide f xs ss b) : efxB f xs ss b = true := by
  unfold efxB
  rw [List.all_eq_true]
  intro i _
  split
  · next x s hx hs =>
    by_cases hsb : s = !b
    · subst hsb
      simp [h i x hx hs]
    · cases s <;> cases b <;> simp_all
  · rfl

theorem tight_check :
    (allBits 4).all (fun S =>
      !(efxB tf1 txs S true && efxB tf2 txs S false) ||
        decide (1000 * (val tf1 txs S true * val tf2 txs S false)
          ≤ 502 * (val tf1 txs tX true * val tf2 txs tX false))) = true := by
  decide

/-- Every EFX allocation of the instance keeps at most 50.2% of the Nash product of `tX`. -/
theorem tight_instance (S : List Bool) (hl : S.length = 4)
    (h1 : efxSide tf1 txs S true) (h2 : efxSide tf2 txs S false) :
    1000 * (val tf1 txs S true * val tf2 txs S false)
      ≤ 502 * (val tf1 txs tX true * val tf2 txs tX false) := by
  have hall := tight_check
  rw [List.all_eq_true] at hall
  have := hall S (mem_allBits 4 S hl)
  rw [efxB_of_efxSide _ _ _ _ h1, efxB_of_efxSide _ _ _ _ h2] at this
  simpa using this

end EFXNash
