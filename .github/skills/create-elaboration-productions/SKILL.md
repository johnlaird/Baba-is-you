---
name: create-elaboration-productions
description: Specialized guide for writing elaboration productions in Soar agents. Use this skill when creating elaboration rules that derive facts from the current state, maintain derived data, or prepare information relevant to operator proposal or selection. Covers justification-based truth maintenance, naming conventions, common patterns, and anti-patterns. For basic Soar syntax and style conventions, see the soar-style-conventions skill.
license: Proprietary. LICENSE.txt has complete terms
---

# Create Elaboration Productions

> **Note:** This skill focuses on elaboration-specific concerns. For general Soar syntax, naming conventions, and formatting rules, refer to the **soar-style-conventions** skill.

## About Elaborations

Elaboration productions in Soar are rules that entailthe current state **without (directly) affecting the agent's decision making**. They maintain entailed state information those entailments are often precursors used for operator proposal, comparison, and application.

Key characteristic: Elaborations provide **i-support** (instantiation support), meaning their conclusions (or "actions") depend solely on matching conditions in working memory.

## When to Write Elaborations

Create elaborations when you need to:

- **Express derived values** - Calculate distances, costs, totals from base attributes
- **Mark state conditions** - Flag when goals are achieved, resources depleted, thresholds crossed
- **Aggregate data** - Collect or count multiple working memory elements
- **Transform representations** - Convert from one representation to another for easier reasoning

**NOT elaborations:**
- Proposing operators (use operator proposal rules)
- Applying operators (use operator application rules)
- Comparing operators or expressing the desirability of an operator (use preference rules)

## Core Principle: Justification-Based Truth Maintenance

Soar employs justification-based truth maintenance for elaboration rules:

- Rule actions **persist only while conditions are satisfied**
- When conditions become false, actions automatically **retract** (disappear from working memory)
- **Critical rule:** Never test for the **absence** of WMEs that your rule adds (will result in infinite assertion/retraction)

Automatic retraction is powerful: you don't need explicit deletion rules. But it requires discipline—avoid negative tests on your own output.

### The Anti-Pattern to Avoid

```soar
# BAD: Creates a problematic cycle
sp {elaboration*bad*rule
   (state <s> -^computed-value)  # DON'T test for absence of your own output
   -->
   (<s> ^computed-value 42)
}
```

When this rule fires and adds `computed-value`, the condition `-^computed-value` becomes false, so the rule retracts. But then `computed-value` is gone, so the condition is true again, firing the rule again. Infinite loop.

### The Desirable Pattern

```soar
# GOOD: Test only for presence of existing facts
sp {elaboration*good*rule
   (state <s> ^input-value <v>)  # Test for what EXISTS
   -->
   (<s> ^computed-value (+ <v> 10))
}
```

This rule fires when `input-value` exists, creates `computed-value`, and automatically retracts when `input-value` disappears.

## Naming Conventions

> **See soar-style-conventions skill** for complete naming, formatting, and syntax guidelines.

Elaboration rules should follow the general Soar naming pattern `elaborate*<object>*<attribute>` or `elaborate*<context>*<computation>`. Examples:
- `elaborate*block*clear` - places `^clear` attribute on a block
- `elaborate*distance*to*goal` - computes distance to goal
- `elaborate*task*total*cost` - calculates total cost of a task

## Writing Elaborations

### Step 1: Identify What to Compute

What entailed information does your agent need? Examples:
- Distance from current position to goal
- Total cost of a task
- Whether all objectives are complete
- Availability of a resource

### Step 2: Check for Existing Elaborations

Search the agent's `./elaborations/*.soar` (or `elab-*.soar` files) to avoid duplicates. Look for rules computing the same thing.

### Step 3: Plan the Rule Structure

Consider:
- What WMEs (ID attribute value triples) must exist for this computation? (LHS conditions)
- What attribute and value will you create? (RHS action)

Note that an atttribute can have multiple values in Soar, so it is not always the case that a new attribute will be created in the RHS.

### Step 4: Write the Rule

> **See soar-style-conventions skill** for detailed formatting and syntax rules.

Follow the basic template:

```soar
sp {elaborate*state*result-attr
   (state <s> ^attribute1 <value1>
              ^attribute2 <value2>)
   (<value1> ^sub-attr <x>
             ^sub-attr2 <y>)
-->
   (<s> ^result-attr <computed-value>)
}
```

**Key points:**
- Use descriptive variable names (`<current-pos>` not `<cp>`)
- Test only for WMEs that exist (avoid testing absence of your own output)
- Comment complex computations

### Step 5: Verify Conditions

Before finalizing, ask:
- [ ] Am I testing only for WMEs that **exist** in working memory?
- [ ] Am I avoiding negative tests (`-^attr value`) on WMEs I will assert ?
- [ ] Do all variables on the RHS appear in the LHS conditions?
- [ ] Is the elaboration focused (should not also include a proposal, preference, etc.)

## Common Patterns

See [PATTERNS.md](references/PATTERNS.md) for detailed examples of:

1. **Derived Computation** - Calculate distance, cost, aggregates
2. **Status Marking** - Flag conditions (goal achieved, resource depleted)
3. **Conditional Elaboration** - Add facts based on state context
4. **Initialization** - Set up state structure at agent startup
5. **Aggregation** - Count or collect multiple WMEs

Each pattern includes complete working examples.

## Anti-Patterns to Avoid

See [ANTI_PATTERNS.md](references/ANTI_PATTERNS.md) for detailed guidance on:

1. Testing for absence of own output (creates cycles)
2. Proposing operators in elaborations (wrong rule type)
3. Over-combining unrelated logic (breaks separation of concerns)
4. Circular elaboration dependencies
5. Modifying operator structures

## File Organization

Organize elaborations within an agent folder:

```
agent-folder/                       # This folder will usually just be the name of the Soar agent
├── <agent-name>_source.soar        # Sources all top-level Soar files
├── elaborations/                   # All elaborations should be located in this folders
    ├── elaborations_source.soar    # Sources all the .soar files in elaborations/
    ├── elaborations.soar           # General elaborations file
    ├── top-state.soar              # Elaborations specifically focused on maintaining the top-state structure
    ├── <datastructure>.soar        # Elaborations for a specific datastructure 
    ├── <datastructure2>.soar       # Elaborations for a different datastructure
    └── monitor.soar                # (Optional) Read-only monitoring rules (elaborations with only write statements in the RHS)
```

Because files are located in elaborations/, elaboration files for specific datastructures need not use "elaborate" in the filename.


**Always document state structure in `datamap.soar`** so elaborations have clear context.

## Testing Elaborations

Verify your elaborations work correctly:

- [ ] Rules fire when conditions are met (use `trace` or `print`)
- [ ] Actions retract when conditions become false
- [ ] Derived values update correctly when source attributes change
- [ ] No circular dependencies between elaborations
- [ ] All variables properly bound

Use Soar's debugging tools:
- `trace 2` — See all rule firings
- `print --operator` — See current state
- `preferences` — View preference memory

## Example elaborations are available in `assets/`

- `assets/ELABORATION_EXAMPLES_1.soar` — [Placeholder - to be completed with specific examples]
- `assets/ELABORATION_EXAMPLES_2.soar` — [Placeholder - to be completed with specific examples]
- `assets/ELABORATION_TEMPLATES.soar` — [Placeholder - to be completed with reusable templates]

These files contain working examples extracted from real Soar agents demonstrating each pattern.

## References

- **[PATTERNS.md](references/PATTERNS.md)** - Detailed pattern examples with code
- **[ANTI_PATTERNS.md](references/ANTI_PATTERNS.md)** - What to avoid and why
- Soar Manual section on elaborations and justification-based truth maintenance
