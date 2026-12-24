/-!
  LogicSynth — Lean 4 Formalization (Core Lean 4, no Mathlib, zero sorry)
  Đề tài 35 — Toán rời rạc (Discrete Mathematics)

  Formalized theorem groups (Table 4.1):
  1. Functional completeness of {NAND} and {NOR} (Theorem 6.2(e), (f)):
     `toNand_correct`, `toNor_correct`
  2. Two-level AND-OR -> NAND-NAND equivalence:
     `nandNand_correct`
  3. Quine-McCluskey merge lemma (Equation 2.1):
     `merge_lemma`, `merge_implicant`
  4. Theorem 6.5 (every minimum DNF consists solely of prime implicants):
     `drop_literal`, `minimal_terms_are_prime`
  5. Textbook Example 6.7 verification:
     `example_6_7`, `example_6_7_counts`
-/

namespace LogicSynth

abbrev Env := Nat → Bool
abbrev Lit := Nat × Bool
abbrev Term := List Lit
abbrev Sop := List Term

/-- Elementary Boolean gate primitives. -/
def bnand (a b : Bool) : Bool := !(a && b)
def bnor  (a b : Bool) : Bool := !(a || b)

/-- Boolean expression language over {0, 1, x_i, ¬, ∧, ∨}. -/
inductive Expr where
  | const (b : Bool)
  | var   (i : Nat)
  | not   (e : Expr)
  | and   (a b : Expr)
  | or    (a b : Expr)
  deriving Repr

/-- Pure NAND-only expression language. -/
inductive NandExpr where
  | var  (i : Nat)
  | nand (a b : NandExpr)
  deriving Repr

/-- Pure NOR-only expression language. -/
inductive NorExpr where
  | var (i : Nat)
  | nor (a b : NorExpr)
  deriving Repr

def Expr.eval (env : Env) : Expr → Bool
  | .const b => b
  | .var i   => env i
  | .not e   => !(e.eval env)
  | .and a b => a.eval env && b.eval env
  | .or  a b => a.eval env || b.eval env

def NandExpr.eval (env : Env) : NandExpr → Bool
  | .var i    => env i
  | .nand a b => bnand (a.eval env) (b.eval env)

def NorExpr.eval (env : Env) : NorExpr → Bool
  | .var i   => env i
  | .nor a b => bnor (a.eval env) (b.eval env)

/-- Helper combinators in NAND-only basis (Theorem 6.2(e)). -/
def nNot (e : NandExpr) : NandExpr := .nand e e
def nAnd (a b : NandExpr) : NandExpr := nNot (.nand a b)
def nOr  (a b : NandExpr) : NandExpr := .nand (nNot a) (nNot b)
def nOne : NandExpr := .nand (.var 0) (nNot (.var 0))
def nZero : NandExpr := nNot nOne

def toNand : Expr → NandExpr
  | .const true  => nOne
  | .const false => nZero
  | .var i       => .var i
  | .not e       => nNot (toNand e)
  | .and a b     => nAnd (toNand a) (toNand b)
  | .or  a b     => nOr  (toNand a) (toNand b)

/-- Theorem 6.2(e): translating any {¬, ∧, ∨, 0, 1} formula to NAND-only preserves semantics. -/
theorem toNand_correct (env : Env) (e : Expr) :
    (toNand e).eval env = e.eval env := by
  induction e with
  | const b =>
    cases b <;> cases (env 0) <;> decide
  | var i => rfl
  | not e ih =>
    simp only [toNand, nNot, NandExpr.eval, Expr.eval, ih]
    generalize e.eval env = v
    cases v <;> decide
  | and a b iha ihb =>
    simp only [toNand, nAnd, nNot, NandExpr.eval, Expr.eval, iha, ihb]
    generalize a.eval env = va
    generalize b.eval env = vb
    cases va <;> cases vb <;> decide
  | or a b iha ihb =>
    simp only [toNand, nOr, nNot, NandExpr.eval, Expr.eval, iha, ihb]
    generalize a.eval env = va
    generalize b.eval env = vb
    cases va <;> cases vb <;> decide

/-- Helper combinators in NOR-only basis (Theorem 6.2(f)). -/
def rNot (e : NorExpr) : NorExpr := .nor e e
def rOr  (a b : NorExpr) : NorExpr := rNot (.nor a b)
def rAnd (a b : NorExpr) : NorExpr := .nor (rNot a) (rNot b)
def rZero : NorExpr := .nor (.var 0) (rNot (.var 0))
def rOne  : NorExpr := rNot rZero

def toNor : Expr → NorExpr
  | .const true  => rOne
  | .const false => rZero
  | .var i       => .var i
  | .not e       => rNot (toNor e)
  | .and a b     => rAnd (toNor a) (toNor b)
  | .or  a b     => rOr  (toNor a) (toNor b)

/-- Theorem 6.2(f): translating any {¬, ∧, ∨, 0, 1} formula to NOR-only preserves semantics. -/
theorem toNor_correct (env : Env) (e : Expr) :
    (toNor e).eval env = e.eval env := by
  induction e with
  | const b =>
    cases b <;> cases (env 0) <;> decide
  | var i => rfl
  | not e ih =>
    simp only [toNor, rNot, NorExpr.eval, Expr.eval, ih]
    generalize e.eval env = v
    cases v <;> decide
  | and a b iha ihb =>
    simp only [toNor, rAnd, rNot, NorExpr.eval, Expr.eval, iha, ihb]
    generalize a.eval env = va
    generalize b.eval env = vb
    cases va <;> cases vb <;> decide
  | or a b iha ihb =>
    simp only [toNor, rOr, rNot, NorExpr.eval, Expr.eval, iha, ihb]
    generalize a.eval env = va
    generalize b.eval env = vb
    cases va <;> cases vb <;> decide

/-! ### DNF semantics and list concatenation lemmas -/

def litVal (env : Env) (l : Lit) : Bool :=
  if l.2 then env l.1 else !(env l.1)

def termVal (env : Env) : Term → Bool
  | []      => true
  | l :: ls => litVal env l && termVal env ls

def sopVal (env : Env) : Sop → Bool
  | []      => false
  | t :: ts => termVal env t || sopVal env ts

def litCount : Sop → Nat
  | []      => 0
  | t :: ts => t.length + litCount ts

theorem termVal_append (env : Env) (a b : Term) :
    termVal env (a ++ b) = (termVal env a && termVal env b) := by
  induction a with
  | nil => simp [termVal]
  | cons l ls ih =>
    simp only [List.cons_append, termVal, ih]
    generalize litVal env l = v1
    generalize termVal env ls = v2
    generalize termVal env b = v3
    cases v1 <;> cases v2 <;> cases v3 <;> decide

theorem sopVal_append (env : Env) (a b : Sop) :
    sopVal env (a ++ b) = (sopVal env a || sopVal env b) := by
  induction a with
  | nil => simp [sopVal]
  | cons t ts ih =>
    simp only [List.cons_append, sopVal, ih]
    generalize termVal env t = v1
    generalize sopVal env ts = v2
    generalize sopVal env b = v3
    cases v1 <;> cases v2 <;> cases v3 <;> decide

theorem litCount_append (a b : Sop) :
    litCount (a ++ b) = litCount a + litCount b := by
  induction a with
  | nil => simp [litCount]
  | cons t ts ih =>
    simp only [List.cons_append, litCount, ih]
    omega

/-- Two-level NAND-NAND evaluation of a DNF (De Morgan cancels inner inversions). -/
def nandNandEval (env : Env) (d : Sop) : Bool :=
  !(d.foldr (fun t acc => !(termVal env t) && acc) true)

theorem nandNand_correct (env : Env) (d : Sop) :
    nandNandEval env d = sopVal env d := by
  unfold nandNandEval
  induction d with
  | nil => decide
  | cons t ts ih =>
    simp only [List.foldr_cons, sopVal]
    generalize termVal env t = vt
    generalize List.foldr (fun t acc => !(termVal env t) && acc) true ts = acc
    rw [← ih]
    cases vt <;> cases acc <;> decide

/-! ### Quine-McCluskey merge lemma (Equation 2.1) -/

def Implicant (f : Env → Bool) (t : Term) : Prop :=
  ∀ env : Env, termVal env t = true → f env = true

def Represents (f : Env → Bool) (d : Sop) : Prop :=
  ∀ env : Env, sopVal env d = f env

theorem merge_lemma (x k : Bool) :
    ((x && k) || ((!x) && k)) = k := by
  cases x <;> cases k <;> decide

theorem merge_implicant (f : Env → Bool) (i : Nat) (k : Term)
    (h1 : Implicant f ((i, true) :: k))
    (h0 : Implicant f ((i, false) :: k)) :
    Implicant f k := by
  intro env hk
  cases hx : env i with
  | true =>
    apply h1 env
    simp [termVal, litVal, hx, hk]
  | false =>
    apply h0 env
    simp [termVal, litVal, hx, hk]

/-! ### Theorem 6.5: every minimal DNF contains only prime implicants -/

theorem drop_literal (f : Env → Bool) (pre post : Sop) (t1 t2 : Term) (l : Lit)
    (hrep : Represents f (pre ++ (t1 ++ l :: t2) :: post))
    (hK : Implicant f (t1 ++ t2)) :
    Represents f (pre ++ (t1 ++ t2) :: post) ∧
    litCount (pre ++ (t1 ++ t2) :: post) < litCount (pre ++ (t1 ++ l :: t2) :: post) := by
  constructor
  · intro env
    have hold := hrep env
    rw [sopVal_append, sopVal_append] at hold ⊢
    simp only [sopVal] at hold ⊢
    have hmono : ∀ (a b : Bool), (a = true → b = true) → (a || b) = b := by
      intro a b h; cases a <;> cases b <;> first | rfl | (exact absurd (h rfl) Bool.noConfusion)
    -- Show new term implies f(env) and old term implies new term
    have hold_imp_new : termVal env (t1 ++ l :: t2) = true → termVal env (t1 ++ t2) = true := by
      rw [termVal_append, termVal_append]
      simp only [termVal]
      intro h
      generalize termVal env t1 = v1 at h ⊢
      generalize litVal env l = vl at h
      generalize termVal env t2 = v2 at h ⊢
      cases v1 <;> cases vl <;> cases v2 <;> simp_all
    cases hnew : termVal env (t1 ++ t2) with
    | false =>
      have ht_old : termVal env (t1 ++ l :: t2) = false := by
        cases ho : termVal env (t1 ++ l :: t2) with
        | false => rfl
        | true =>
          have := hold_imp_new ho
          rw [this] at hnew; cases hnew
      rw [ht_old] at hold
      exact hold
    | true =>
      have hf := hK env hnew
      rw [hf]
      generalize sopVal env pre = vp
      cases vp <;> decide
  · simp only [litCount_append, litCount, List.length_append, List.length_cons]
    omega

def Minimal (f : Env → Bool) (d : Sop) : Prop :=
  Represents f d ∧ ∀ d' : Sop, Represents f d' → litCount d ≤ litCount d'

/-- Theorem 6.5: in a minimum DNF, no literal can be removed while remaining an implicant. -/
theorem minimal_terms_are_prime (f : Env → Bool) (d : Sop) (hmin : Minimal f d)
    (pre post : Sop) (t1 t2 : Term) (l : Lit) (hd : d = pre ++ (t1 ++ l :: t2) :: post) :
    ¬ Implicant f (t1 ++ t2) := by
  intro hK
  subst hd
  have h := drop_literal f pre post t1 t2 l hmin.1 hK
  have hle := hmin.2 _ h.1
  have hlt := h.2
  omega

/-! ### Textbook Example 6.7: f = Σ m(0, 1, 2, 5, 6, 7) -/

def ex67_full : Sop :=
  [ [(0,false),(1,false),(2,false)],
    [(0,false),(1,false),(2,true)],
    [(0,false),(1,true),(2,false)],
    [(0,true),(1,false),(2,true)],
    [(0,true),(1,true),(2,false)],
    [(0,true),(1,true),(2,true)] ]

def ex67_min : Sop :=
  [ [(0,false),(1,false)],
    [(1,true),(2,false)],
    [(0,true),(2,true)] ]

theorem example_6_7 (x y z : Bool) :
    let env : Env := fun i => match i with | 0 => x | 1 => y | _ => z
    sopVal env ex67_min = sopVal env ex67_full := by
  cases x <;> cases y <;> cases z <;> decide

theorem example_6_7_counts :
    litCount ex67_min = 6 ∧ litCount ex67_full = 18 := by
  decide

end LogicSynth
