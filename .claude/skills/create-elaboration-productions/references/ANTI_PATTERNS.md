# Anti-Patterns in Elaboration Productions

Common mistakes to avoid when writing elaboration rules, with explanations and corrections.

## Anti-Pattern 1: Testing for Absence of Your Own Output

The most common mistake: creating a problematic cycle by testing for the absence of an attribute your rule adds.

This always causes failure in elaborations.  NEVER do this. If you test for the absence of something that is added on the
RHS in an elaboration production, it will result in a bug.

### The Problem

```soar
# BAD: Creates an infinite cycle
sp {elaborations*bad*negated-test*for-added-WME
   (state <s> ^superstate nil
             -^computed-value)  # Testing for absence of own output -- results in immediate retraction!
   -->
   (<s> ^computed-value 42)
}
```

### Why It's Wrong

1. When the agent starts, `computed-value` doesn't exist, so `-^computed-value` is true
2. The rule fires and adds `computed-value`
3. Now the condition `-^computed-value` is false (the value exists)
4. The rule retracts its action, removing `computed-value`
5. Now the condition `-^computed-value` is true again
6. Jump to step 2 → infinite loop

### The Fix

Test only for the **presence** of facts that come from other sources, not from your rule:

```soar
# GOOD: Tests for existence of source attributes
sp {elaborations*good*rule
   (state <s> ^input-value <v>)  # Test what EXISTS
   -->
   (<s> ^computed-value (+ <v> 10))
}
```

Now:
- When `input-value` exists, the rule fires and adds `computed-value`
- When `input-value` disappears, the condition is false and the rule automatically retracts
- No cycle

### Related Mistake: Negation on Derived Values

Don't write elaborations that test for absence of OTHER elaborations' output:

```soar
# RISKY: Depends on another elaboration's output
sp {elaborations*risky*rule
   (state <s> ^item <item>
              -{(<item> ^already-processed)})  # Depends on elab-mark-processed
   -->
   (<item> ^needs-processing true)
}
```

If `elab-mark-processed` is the ONLY rule that adds `already-processed`, this works. But if multiple elaborations could add it, or if the logic changes, bugs can hide. **Prefer positive tests** when possible.

---

## Anti-Pattern 2: Proposing Operators in Elaborations

Elaborations should derive facts, not make decisions. Proposing operators is the job of **operator proposal rules**, not elaborations.

### The Problem

```soar
# BAD: Elaborations shouldn't propose operators
sp {elaborations*bad*operator*proposal
   (state <s> ^item <item>
              ^item.value > 100)
   -->
   (<s> ^operator <op> +)  # Wrong! This is proposal, not elaboration
   (<op> ^name process
         ^target <item>)
}
```

### Why It's Wrong

- Elaborations have **o-support** (observational support): conclusions follow directly from conditions
- Operators have **i-support** (instantiation support): they represent agent decisions
- Mixing elaborations with operator proposals breaks the conceptual model
- Makes debugging harder—you can't tell what's decision vs. observation

### The Fix

Create a **separate operator proposal rule**:

```soar
# GOOD: Elaboration derives the fact
sp {elaborations*mark*high-value*item
   (state <s> ^item <item>)
   (<item> ^value <v>)
   ({<v> > 100})
   -->
   (<item> ^high-priority true)
}

# GOOD: Separate proposal rule uses the elaboration
sp {propose-process-item
   (state <s> ^item <item>)
   (<item> ^high-priority true)
   -->
   (<s> ^operator <op> +)
   (<op> ^name process
         ^target <item>)
}
```

This separation:
- Keeps elaborations focused on facts
- Makes proposals explicit and testable
- Allows preferences to rank proposals

---

## Anti-Pattern 3: Over-Combining Unrelated Logic

Don't merge multiple unrelated elaborations into a single rule. Each elaboration should have one clear purpose.

### The Problem

```soar
# BAD: Too much in one rule, hard to maintain
sp {elaborations*everything
   (state <s> ^item <item>
              ^player <player>
              ^goal <goal>
              ^board <board>)
   -->
   (<item> ^value 10)
   (<player> ^score 5)
   (<goal> ^progress 50)
   (<board> ^initialized true)
}
```

### Why It's Wrong

- Hard to understand what the rule does (four separate concerns)
- If one part needs updating, you might break the others
- Harder to test and debug
- Violates separation of concerns

### The Fix

Split into focused elaborations:

```soar
# GOOD: Each rule has one clear purpose
sp {elaborations*initialize*item*value
   (state <s> ^item <item>
              -{(<item> ^value)})
   -->
   (<item> ^value 10)
}

sp {elaborations*initialize*player*score
   (state <s> ^player <player>
              -{(<player> ^score)})
   -->
   (<player> ^score 0)
}

sp {elaborations*initialize*goal
   (state <s> ^goal <goal>
              -{(<goal> ^progress)})
   -->
   (<goal> ^progress 0)
}

sp {elaborations*initialize*board
   (state <s> ^board <board>
              -{(<board> ^initialized)})
   -->
   (<board> ^initialized true)
}
```

Benefits:
- Each rule's purpose is clear from its name
- Easy to enable/disable individual elaborations
- Easier to test
- Changes to one don't affect others

---

## Anti-Pattern 4: Circular Elaboration Dependencies

Elaborations that depend on each other's output in a cycle create non-deterministic behavior.

### The Problem

```soar
# BAD: Circular dependency
sp {elaborations*compute*a
   (state <s> ^value-b <b>)
   -->
   (<s> ^value-a (* <b> 2))
}

sp {elaborations*compute*b
   (state <s> ^value-a <a>)
   -->
   (<s> ^value-b (* <a> 3))
}
```

When `value-b` changes:
1. `elab-compute-a` fires, creating `value-a`
2. `elab-compute-b` sees `value-a` and fires, updating `value-b`
3. This triggers `elab-compute-a` again
4. Results are unpredictable and inefficient

### The Fix

Identify the actual data flow and create a linear dependency:

```soar
# GOOD: Linear chain, no cycles
sp {elaborations*compute*intermediate
   (state <s> ^raw-input <input>)
   -->
   (<s> ^processed-value (* <input> 1.5))
}

sp {elaborations*compute*final
   (state <s> ^processed-value <pv>)
   -->
   (<s> ^final-result (+ <pv> 10))
}
```

Or, if you need both to exist, rewrite to eliminate dependency:

```soar
# GOOD: Both computed from independent source
sp {elaborations*compute*a*from-source
   (state <s> ^source <src>)
   -->
   (<s> ^value-a (* <src> 2))
}

sp {elaborations*compute*b*from-source
   (state <s> ^source <src>)
   -->
   (<s> ^value-b (* <src> 3))
}
```

---

## Anti-Pattern 5: Modifying Operator Attributes in Elaborations

Elaborations should not modify operator structures or change the state in ways that affect operator selection.

### The Problem

```soar
# BAD: Elaborations shouldn't modify operators
sp {elaborations*bad*operator*mod
   (state <s> ^operator <op>)
   (<op> ^name move)
   -->
   (<op> ^estimated-time 5)  # Modifying operator in elaboration
}
```

While this may work, it violates conceptual boundaries:
- Elaborations should derive facts about the **state**
- Operators are **selected and applied**—not modified by elaborations
- This makes it unclear when operator modifications occur

### The Fix

If you need to compute operator properties, do it in the **operator proposal rule**:

```soar
# GOOD: Compute properties at proposal time
sp {propose-move-operator
   (state <s> ^current-location <loc>
              ^target <tgt>)
   (<loc> ^distance-to <d>)
   (<d> ^target <tgt> ^value <dist>)
   -->
   (<s> ^operator <op> +)
   (<op> ^name move
         ^target <tgt>
         ^estimated-time (/ <dist> 5))
}
```

Or, compute properties as a separate elaboration on **state**, not on operators:

```soar
# GOOD: Elaborate state, not operators
sp {elaborations*compute*operator*time
   (state <s> ^current-operator <op>)
   (<op> ^name move
         ^distance <dist>)
   -->
   (<s> ^move-estimate (* <dist> 0.1))
}
```

---

## Anti-Pattern 6: Side Effects and Non-Determinism

Elaborations that depend on WME ordering, agent history, or non-deterministic computations can behave unpredictably.

### The Problem

```soar
# RISKY: Depends on order of items in memory
sp {elaborations*questionable*aggregation
   (state <s> ^item <i1>)
   (<i1> ^next <i2>)
   -->
   (<s> ^next-item <i2>)  # Which <i1>? If multiple exist, unpredictable
}
```

### The Fix

Make elaborations **deterministic** by being explicit:

```soar
# GOOD: Clear and deterministic
sp {elaborations*first*item*next
   (state <s> ^item <item>
              -^first-processed)
   (<item> ^id 1
           ^next <next-id>)
   -->
   (<s> ^first-processed true)
   (<s> ^next-item <next-id>)
}
```

Or use aggregation:

```soar
# GOOD: Aggregate all items and their next values
sp {elaborations*collect*next-items
   (state <s> ^item <item>)
   (<item> ^next <next-item>)
   -->
   (<s> ^item-successor <pair>)
   (<pair> ^item <item>
           ^next <next-item>)
}
```

---

## Anti-Pattern 7: Assuming Order of Elaboration Firing

Don't assume elaborations fire in a particular order within a decision cycle.

### The Problem

```soar
# BAD: Assumes elab-1 fires before elab-2
sp {elaborations*1
   (state <s> ^input <v>)
   -->
   (<s> ^intermediate <v>)
}

sp {elaborations*2
   (state <s> ^intermediate <v>)  # Assumes elab-1 already fired
   -->
   (<s> ^final (+ <v> 10))
}
```

In a single decision cycle, if both conditions are met, they both fire, but Soar doesn't guarantee order.

### The Fix

Chain elaborations explicitly when order matters:

```soar
# GOOD: Clear dependency chain
sp {elaborations*compute*derived*1
   (state <s> ^base-input <v>)
   -->
   (<s> ^derived-1 (* <v> 2))
}

sp {elaborations*compute*derived*2
   (state <s> ^derived-1 <d1>)  # Clearly depends on derived-1
   -->
   (<s> ^derived-2 (+ <d1> 10))
}
```

---

## Summary Checklist

When writing elaborations, avoid:

- [ ] Testing for absence of your own output (`-^what-you-add`)
- [ ] Proposing operators (use operator proposal rules instead)
- [ ] Combining unrelated logic in one rule
- [ ] Creating circular dependencies between elaborations
- [ ] Modifying operator structures (elaborate state instead)
- [ ] Depending on non-deterministic WME ordering
- [ ] Assuming elaboration firing order
- [ ] Modifying preferences or decision logic

**Keep elaborations pure:** input → output, with no side effects beyond adding the derived WME.
