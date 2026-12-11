---
name: create-preference-productions
description: Specialized guide for writing preference productions in Soar agents. Use this skill when creating preference rules that guide operator selection through comparative evaluations (better, worse, best, worst). Covers evaluation-based preferences, symbolic and numeric comparisons, common patterns, and anti-patterns. For basic Soar syntax and style conventions, see the soar-style-conventions skill.
license: Proprietary. LICENSE.txt has complete terms
---

# Create Preference Productions

**Note:** This skill focuses on creating preference rules that guide operator selection. Refer to the **soar-style-conventions** skill for Soar syntax, naming conventions, and formatting rules. Refer to the **create-operator-productions** skill for creating operator proposal and application rules.

## About Preference Productions

Preference productions in Soar are rules that **express the desirability of candidate operators**. Every proposed operator has at least an acceptable preference (`+`) indicated that it is a potential candidate. Additional preferences then can be produced via productions. These additional preferences express further decision-making criteria. Preferences can express an evaluation of a candidate operator (`best` or `worst`) or can compare operators to one another (`better` or `worse`). Preferences can also indicate indifference (unary or binary indifferent `=` preferences) and strong task constraints, such as that an operator is required or prohibited in a specific task context.

Key characteristic: Preference productions fire during Soar's elaboration phase. They create **operator preferences** that influence operator selection in Soar's decision process. Preferences may resolve operator ties and conflicts. They generally express operator desirability. Productions in Soar cannot "see" (match or test against) preferences in memory (other than acceptable preferences). Soar's decision procedure sorts thru the preferences and if there is no obvious choice given the preferences, Soar will create an impasse. This is a key aspect of the design of Soar and means that an agent generally has the capability to learn to improve its preferences for any decision given experience.

## When to Write Preference Productions

Create preference productions when you need to:

- **Compare operators** - Express which operator is better/worse in a given context
- **Rank operators** - Identify the best or worst operator among candidates
- **Express hard constraints** - Require or prohibit specific operators based on conditions
- **Resolve ties** - Provide decision criteria when multiple operators are equally acceptable
- **Encode domain knowledge** - Capture strategic or heuristic operator selection

**NOT preference productions:**
- Proposing operators (use operator proposal rules)
- Applying operator effects (use operator application rules)
- Deriving facts from state (use elaboration rules)

## Preference Types for Evaluation

Soar supports several preference types for expressing operator desirability:

| Syntax | Preference Type | Meaning |
|--------|----------------|---------|
| `(<s> ^operator <o1> > <o2>)` | Better (binary) | Operator `<o1>` is better than `<o2>` |
| `(<s> ^operator <o1> < <o2>)` | Worse (binary) | Operator `<o1>` is worse than `<o2>` |
| `(<s> ^operator <o>)` or `>` | Best (unary) | Operator `<o>` is the best choice |
| `(<s> ^operator <o> <)` | Worst (unary) | Operator `<o>` is the worst choice |
| `(<s> ^operator <o1> = <o2>)` | Indifferent (binary) | Operators are equally desirable |
| `(<s> ^operator <o> =)` | Indifferent (unary) | Operator is indifferent |
| `(<s> ^operator <o> !)` | Require | Operator must be selected |
| `(<s> ^operator <o> ~)` | Prohibit | Operator cannot be selected |
| `(<s> ^operator <o> -)` | Reject | Operator is rejected |


## Core Principles

### 1. Comparative Evaluation

Preference rules typically compare operators based on:
- **Goal relevance** - How directly an operator moves toward the goal
- **Heuristic value** - Domain-specific estimates of operator quality
- **Resource efficiency** - Cost, time, or resource consumption
- **Risk assessment** - Safety, reliability, or probability of success

### 2. Binary vs. Unary Preferences

**Binary preferences** compare two specific operators:
```soar
# Better: <op1> is better than <op2>
(<s> ^operator <op1> > <op2>)
```

**Unary preferences** assert absolute quality:
```soar
# Best: <op> is the best among all proposed operators
(<s> ^operator <op> >)
```

### 3. Transitive Preference Chains

Soar automatically handles transitive relationships:
- If A > B and B > C, then A > C
- Use binary preferences to build preference chains
- Use unary best/worst when the choice is clear

## Naming Conventions

Preference rule naming should follow the pattern: `<domain>*<evaluate|compare|select>*<operator>*<criterion>`

Common patterns:
- `evaluate*<operator>*best*<condition>` - Unary best preference
- `evaluate*<operator>*better*<criterion>` - Binary better preference
- `compare*<operator1>*<operator2>*<criterion>` - Explicit comparison
- `select*<operator>*<constraint>` - Hard constraints (require/prohibit)

Examples from Blocks World agents:
- `evaluate*move-block*best*move-block-to-table`
- `evaluate*move-block*better*move-to-goal`
- `prefer-move-over-wait`
- `select*emergency-stop*require`

## Common Preference Patterns

### Pattern 1: Best - Goal-Achieving Operator

Mark an operator as best when it directly achieves a goal condition:

```soar
# From BW-Hierarchical agent
sp {evaluate*move-block*best*move-block-to-table
   (state <s> ^name blocks-world
             -^inplace-object <block1>
              ^object <table>
              ^ontop <ontop>
              ^desired <d>
              ^operator <op1> +)
   (<table> ^name table)
   (<ontop> ^top-block <block1>
            ^bottom-block { <> <table> <block2> })
   (<op1> ^name move-block
          ^moving-block <block1>
          ^destination <table>)
-->
   (<s> ^operator <op1> >)
}
```

**Key elements:**
- Tests for proposed (acceptable) operator: `^operator <op1> +`
- Verifies goal relevance: block not in place, needs to move to table
- Unary best preference: `^operator <op1> >`
- Also includes indifferent (=) to avoid ties with multiple blocks

### Pattern 2: Better - Comparative Heuristic

Compare two operators where one is clearly superior based on domain knowledge:

```soar
# From BW-Hierarchical agent
# If block2 is in place, and there is a goal (desired) to have block1 ontop of block2
# And the operator to move block1 ontop of block2 is proposed, then, if there is any other
# operator proposed, moving block1 ontop of block2 is the better candidate.
sp {evaluate*move-block*better*move-to-goal
   (state <s> ^name blocks-world
              ^inplace-object <block2>
              ^desired <d>
              ^operator <op1> +
              ^operator { <> <op1> <op2> } +)
   (<d> ^ontop <ontop>)
   (<ontop>  ^top-block <block1>
             ^bottom-block <block2>)
   (<op1> ^name move-block
          ^moving-block <block1>
          ^destination <block2>)
-->
   (<s> ^operator <op1> > <op2>)
}
```

**Key elements:**
- Tests two different proposed operators: `<op1>` and `{ <> <op1> <op2> }`
- Identifies goal-relevant move: moving to destination that matches goal
- Binary better preference: `^operator <op1> > <op2>`
- Establishes preference ordering among all operators

### Pattern 3: Worst - Create Preferences from Evaluation

When operator evaluation produces symbolic values (best, worst), convert to preferences:

```soar
# From water-jug-tie agent
sp {apply*create-preferences*worst
   (state <s> ^operator <op>
              ^evaluation <x>
              ^superstate <ss>)
   (<op> ^name create-preferences)
   (<x> ^super-operator <so>
        ^value worst)
-->
   (<ss> ^operator <so> <, =)
}
```

**Key elements:**
- Fires during subgoal resolution (operator tie impasse)
- Reads evaluation result: `^value worst`
- Creates worst preference on superstate: `(<ss> ^operator <so> <)`
- Also adds indifferent to allow selection if all are worst

### Pattern 4: Better - Numeric Comparison

Compare operators based on numeric evaluations:

```soar
# From default selection knowledge
sp {selection*compare*higher-evaluation-better
   :default
   (state <s> ^name selection
              ^superstate <ss>
              ^evaluation <e1>
              ^evaluation { <> <e1> <e2> })
   (<ss> ^problem-space <p2>
         ^desired <d>)
   (<e1> ^superoperator <o1>
         ^numeric-value <v>
         ^desired <d>)
   (<e2> ^superoperator <o2>
         ^numeric-value < <v>
         ^desired <d>)
   (<d> ^better higher)
-->
   (<ss> ^operator <o2> < <o1>)
}
```

**Key elements:**
- Tests for two evaluations with different numeric values
- Compares numeric-value attributes: `^numeric-value < <v>`
- Checks desired direction: `(<d> ^better higher)`
- Creates worse preference for lower-valued operator

### Pattern 5: Best - Symbolic Evaluation Mapping

Convert symbolic evaluation results to best preferences:

```soar
# From default selection knowledge
sp {selection*select*success-evaluation-becomes-best-preference
   :default
   (state <s> ^name selection
              ^superstate <ss>
              ^evaluation <e1>)
   (<ss> ^desired <eb>)
   (<e1> ^symbolic-value << partial-success success >>
         ^desired <eb>
         ^superoperator <o1>)
-->
   (<ss> ^operator <o1> >)
}
```

**Key elements:**
- Tests for success or partial-success evaluation
- Creates unary best preference on superstate
- Uses multi-value test: `<< partial-success success >>`
- Common pattern in evaluation-based selection

## Advanced Patterns

### Chained Comparisons

Build preference hierarchies through multiple binary preferences:

```soar
# Prefer goal-achieving moves
sp {prefer*move-to-goal*over*others
   (state <s> ^operator <goal-op> +
              ^operator <other-op> +
              ^desired.location <goal-loc>)
   (<goal-op> ^name move
              ^destination <goal-loc>)
   (<other-op> ^name move
              -^destination <goal-loc>)
-->
   (<s> ^operator <goal-op> > <other-op>)
}

# Among non-goal moves, prefer closer to goal
sp {prefer*closer-to-goal
   (state <s> ^operator <op1> +
              ^operator <op2> +
              ^desired.location <goal-loc>
              ^distance-to-goal <d1>
              ^distance-to-goal <d2>)
   (<op1> ^name move
          ^destination <dest1>
         -^destination <goal-loc>)
   (<op2> ^name move
          ^destination <dest2>
         -^destination <goal-loc>)
   (<d1> ^location <dest1>
         ^distance <dist1>)
   (<d2> ^location <dest2>
         ^distance { > <dist1> <dist2> })
-->
   (<s> ^operator <op1> > <op2>)
}
```

### Require and Prohibit for Safety

Use hard constraints for critical conditions:

```soar
# Require safety check when danger is present
sp {require*safety-check*when*danger
   (state <s> ^operator <op> +
              ^danger-level high)
   (<op> ^name safety-check)
-->
   (<s> ^operator <op> !)
}

# Prohibit risky actions when resources are low
sp {prohibit*risky-action*low-resources
   (state <s> ^operator <op> +
              ^resources <r>)
   (<op> ^name risky-action)
   (<r> ^level low)
-->
   (<s> ^operator <op> ~)
}
```

## Anti-Patterns to Avoid

### 1. Over-Specification

```soar
# BAD: Too many preferences create conflicts
sp {bad*over-specify
   (state <s> ^operator <op> +)
   (<op> ^name move)
-->
   (<s> ^operator <op> >    # Best
               <op> !      # And require
               <op> =)     # And indifferent
}
```

**Problem:** Context in which different preferences apply can change so better to represent separately.

**Solution:** Choose the most appropriate single preference type. Exception: Generally ok to add an indifferent preference with another preference. For example, (<s> ^operator <o> >, =) indicates "This operator is best and is indifferent to another other operators that also have a best preference".

## Debugging Preference Rules

### Common Issues

1. **No operator selected** - Check for:
   - Conflicting preferences (circular or contradictory)
   - Missing indifferent preferences when all are equal

2. **Unexpected ("wrong") operator selected** - Check for:
   - Missing preference rules
   - Incorrect comparison logic
   - Preference rules not firing (LHS conditions not met)

3. **Operator tie impasse** - Indicates:
   - Multiple operators equally preferred
   - Need additional preference rules or indifferent preferences
   - May be intentional for evaluation

### Debugging Commands

```soar
# View preferences for current state
preferences

# View preferences for specific operator
preferences <operator-id>

# Trace preference phase
watch --preferences

# Explain why operator was/wasn't selected
explain

# View decision procedure details
pref -n  # Show preferences in numeric form
```

## Integration with Operator Evaluation

Preference rules often work in tandem with operator evaluation:

1. **Evaluation subgoal** resolves operator tie
2. **Evaluation rules** produce symbolic or numeric results
3. **Preference rules** convert evaluations to preferences on superstate

Example workflow (from water-jug-tie agent):
```soar
# Step 1: Evaluate-operator creates evaluation structure
sp {evaluate-operator*elaborate*evaluation
   (state <s> ^superoperator <so>)
-->
   (<s> ^evaluation <e>)
   (<e> ^super-operator <so>)
}

# Step 2: Evaluation rules compute value
sp {evaluate-operator*goal-achieved*best
   (state <s> ^evaluation <e>
              ^desired <d>)
   (<e> ^super-operator <so>)
   # ... test if operator achieves goal ...
-->
   (<e> ^value best)
}

# Step 3: Create-preferences converts to preference
sp {apply*create-preferences*best
   (state <s> ^operator <op>
              ^evaluation <x>
              ^superstate <ss>)
   (<op> ^name create-preferences)
   (<x> ^super-operator <so>
        ^value best)
-->
   (<ss> ^operator <so> >, =)
}
```

## File Organization

Preference rules are typically organized in a dedicated file:

```
<agent-name>.soar                   # Source file for the agent. Should be only Soar file in the top-level directory of the app.
agent-folder/                       # This folder will usually just be the name of the Soar agent
├── <agent-name>_source.soar        # Sources all top-level Soar files
├── elaborations/                   # All elaborations should be located in this folders
    ├── elaborations_source.soar    # Sources all the .soar files in elaborations/
    ├── elaborations.soar           # General elaborations file
    ├── top-state.soar              # Elaborations specifically focused on maintaining the top-state structure
    ├── <datastructure>.soar        # Elaborations for a specific datastructure 
    ├── <datastructure2>.soar       # Elaborations for a different datastructure
    └── monitor.soar                # (Optional) Read-only monitoring rules (elaborations with only write statements in the RHS)
├── operator1.soar                  # Proposal and application rules for Op1
├── operator2.soar                  # Proposal and application rules for Op2
├── operator3.soar                  # Proposal and application rules for Op3
└── preferences.soar                # Preferences (especially binary preferences for Ops1, 2 and 3)
```

For problem spaces with 1-3 operators, preferences may be included in operator files and it is common to include unary preferences in an operator file. When there is ambiguity, put preference rules in the preference.soar file.

## Summary

Preference productions provide input for the the agent's **decision-making mechanism**:

- **Better/Worse** - Compares two specific operators
- **Best/Worst** - Assert absolute operator quality
- **Require/Prohibit** - Enforce hard constraints
- **Indifferent** - Express equal desirability

**Key principles:**
1. Use positive tests for operator qualities
2. Avoid obvious circular or conflicting preferences
3. Integrate with evaluation subspace when decisions are complex or require more reasoning (e.g., planning)
4. Test preference rules thoroughly—they control agent behavior

Well-designed preference rules encode your agent's strategic knowledge and decision-making expertise.