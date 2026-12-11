---
name: soar-style-conventions
description: Comprehensive guide to Soar production system coding conventions including syntax, naming, formatting, and file organization. Use this skill as a reference for writing consistent, readable Soar code across elaborations, operators, and other production types.
license: Proprietary. LICENSE.txt has complete terms
---

> **Project Context Note:** For World-convention (`v8`), general Soar, VisualSoar project, and external `^io` conventions pinned by this workspace, always consult `.dependencies/conventions/` (`World-Conventions-Spec-v8.md`, `Soar-Conventions-Spec.md`, `VisualSoar-Project-Conventions.docx`, `IO-Conventions-Proposed.md`). Use this skill alongside `create-{elaboration,operator,preference}-productions` when authoring hand-written rules in `input.soar` / `output.soar` (`IO-024`) or `_escape-<reason>.soar` (`VS-FIL-006`).


# Soar Style Conventions

## About This Skill

This skill establishes coding standards and conventions for writing Soar productions. It covers syntax, naming patterns, formatting rules, and file organization that should be consistent across all production types (elaborations, operator proposals and application rules, preferences, etc.).

## Basic Production Syntax

### Production Structure

All Soar productions follow this basic structure:

```soar
sp {production-name
   (condition-1)
   (condition-2)
   ...
-->
   (action-1)
   (action-2)
   ...
}
```

### Key Elements

- **`sp`** - "soar production" keyword to define a rule
- **Production name** - Unique identifier in curly braces `{name}`
- **Conditions (LHS)** - Pattern matching tests above the arrow
- **Arrow `-->`** - Separates conditions from actions
- **Actions (RHS)** - Working memory modifications below the arrow
- **Closing brace `}`** - Ends the production

### Example

```soar
sp {elaborate*block*clear
   (state <s> ^block <block>)
   (<block> ^name <name>)
   -{(<block> ^on <other-block>)}
-->
   (<block> ^clear yes)
}
```

## Naming Conventions

### Production Names

Use descriptive names with **asterisk separators** (not hyphens or underscores):

```soar
# GOOD: Asterisk separators
sp {elaborate*block*clear}
sp {propose*move*block}
sp {apply*initialize*game}

# BAD: Other separators
sp {elaborate-block-clear}     # Hyphens
sp {propose_move_block}        # Underscores
sp {elaborateBlockClear}       # CamelCase
```

### Production Type Prefixes

Soar is based on a concept called the problem-space computational model (PSCM). Each Soar production should
perform a single PSCM function. By convention, productions identify their PSCM function by name as follows:

- **Elaborations:** `elaborate*` 
- **Operator Proposals:** `propose*`
- **Operator Applications:** `apply*`
- **Preferences:** `prefer*`, `select*`, `reject*`

Use these prefixes to indicate production type. If it appears that a rule could have multiple PSCM functions (and thus)
names, that probably means the functions should be split into separate rules.

### Naming Patterns

**Elaborations:** `elaborate*<object>*<attribute>` or `elaborate*<context>*<computation>`
```soar
sp {elaborate*block*clear}
sp {elaborate*distance*to*goal}
sp {elaborate*task*total*cost}
```

**Operators:** `<type>*<operator-name>` or `<type>*<action>*<object>`
```soar
sp {propose*move*block}
sp {apply*initialize*game}
sp {propose*pickup}
```
When there are multiple problem spaces used by an agent (a common situation), by convention, operator proposals often include the name of the problem space _before_ the PSCM function:

```soar
sp {blocks*propose*pickup}
sp {gripper*propose*open-gripper}
```

### Variable Names

Use descriptive but succint variable names in angle brackets:

```soar
# GOOD: Descriptive names
(<s> ^block <block>)
(<block> ^position <pos>)
(<agent> ^location <loc>)

# ACCEPTABLE: Common abbreviations
(<s> ^block <blk>)          # For simple, obvious contexts
(<s> ^operator <o>)      # Standard abbreviation

# BAD: Cryptic names
(<s> ^block <x>)          # Unclear what x represents
(<thing> ^attr <val2>)   # No semantic meaning
```

## Formatting and Indentation

### Condition Alignment

Align attributes vertically within each condition:

```soar
sp {elaborate*task*status
   (state <s> ^task <task>
              ^current-time <time>
              ^deadline <deadline>)
   (<task> ^start-time <start>
           ^duration <duration>
           ^priority { > 5 <priority>})
   (<deadline> ^value { < <time> <deadline-time>})
-->
   (<task> ^status urgent)
}
```

### Rules for Alignment

1. **Within a condition:** Align `^` symbols in the same column
2. **Between conditions:** Start new conditions at the left margin
3. **Continuation lines:** Indent to match the attribute column above
4. **Nested structures:** Indent consistently for readability

### Action Formatting

Format actions consistently with conditions:

```soar
# Simulate action of robot moving block onto a destination
# Includes removing old state information as well as adding new assertions
sp {apply*move*block
   (state <s> ^operator <op>
              ^world.time <time>)
   (<op> ^name move-block
         ^block <block>
         ^destination <dest>)
-->
   (<block> ^on table <dest> -
            ^moved-at <time>)
   (<dest> ^clear no yes -
           ^top-block <block> none - )
   (<s> ^last-action move-block)
}
```

### Comments

Use consistent commenting style:

```soar
# Single-line comments for explanation of simple rules
sp {elaborate*block*clear
   (state <s> ^block <block>)
   -{(<block> ^on <other-block>)}  # Block has nothing on top
-->
   (<block> ^clear yes)
}

##
# Multi-line comments for complex explanations
# This rule computes the total cost by summing
# labor costs and equipment costs
##
sp {elaborate*task*total*cost
   ...
}
```

### File-Level Comments

Start each file with a header comment that briefly outlines the function of rules in that file.

```soar
# Elaborations for managing possible values for each peg position
# These rules maintain the ^possible-values structure to track which values (1-6)
# remain viable candidates for each peg position based on feedback from prior guesses.
```

## Working Memory Patterns

### Testing Conditions

**Positive Tests :**
```soar
(state <s> ^attribute <value>)        # Test for existence
(<obj> ^status active)                # Test for specific value
(<obj> ^count { > 5 <count>})         # Test with constraints (<count> is bound only if its value is > 5)
```

**Negative Tests (Use Carefully):**
```soar
-^attribute                           # Attribute doesn't exist
^attribute { <> forbidden <value>}    # Value is not "forbidden"
-{(<obj> ^status inactive)}          # Negated conjunction
```

### Variable Binding

Bind variables consistently:

```soar
# GOOD: Clear binding chain
(state <s> ^block <block>)
(<block> ^position <pos>)
(<pos> ^x <x-coord> ^y <y-coord>)

# AVOID: Unbound variables in actions
(<block> ^new-position <new-pos>)     # Where does <new-pos> come from?
```
It is often necessary to create new identifiers in actions but the new identifier should have substructure.
```soar
(<s> ^operator <o> +)  # <o> in this example is not bound to anything on the LHS
(<o> ^name move)       # But more structure is added to the newly created identifier
```

### Multi-Valued Attributes

Handle multiple values correctly:

```soar
# Multiple values of same attribute
(state <s> ^direction <d1> <d2> <d3>)
(<d1> ^name north ^available yes)
(<d2> ^name south ^available no)
(<d3> ^name east ^available yes)

# Or using separate conditions
(state <s> ^direction <dir>)
(<dir> ^name north ^available yes)
```

Note that _all_ possible matches of a rule will be computed by Soar. If two multi-attribute tests need to bind to different variables, then an explicit test is needed.

```soar
(state <s> ^direction <d1> <d2>)  # This will bind to the same item twice. Usually incorrect.
(state <s> ^direction <d1> {<> <d1> <d2>})  # This will bind to two different items but will results in two matches. Usually incorrect.
(state <s> ^direction <d1> {< <d1> <d2>}) # This will result in one match if direction has two unique values. Usually correct.


## File Organization

### Directory Structure

Organize Soar files as follows:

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
├── operator4.soar                  # Proposal rules for Op4
├── operator4/                      # Operator4 is implemented with a collection of suboperators (usually meaning it lacks operator applications)
    ├── elaborations/ 
         ├── elaborations_source.soar    # Sources all the .soar files in elaborations/
         ├── elaborations.soar           # General elaborations file
         ├── problem-space.soar          # Create the problem-space (generally with the name of operator4) 
         ├── <substate-datastructure>.soar        # Elaborations for a specific datastructure 
         └── <substate-datastructure2>.soar       # Elaborations for a different datastructure
    ├── operator4-1.soar                  # Proposal and application rules for Op4, suboperator 1
    ├── operator4-2.soar                  # Proposal and application rules for Op4, suboperator 2    
    └── preferences.soar                  # Preferences (especially binary preferences for Ops 4-1 and 4-2)
```

### File Naming

Use descriptive, consistent file names:

- **Descriptive:** `move-block.soar` not `mb.soar`
- **Hyphen-separated:** `initialize-game.soar` not `initialize_game.soar`
- **Consistent suffixes:** All Soar files end in `.soar`

### Source File Patterns

Use consistent sourcing patterns:

```soar
# In agent_source.soar
source datamap.soar
source elaborations/elaborations_source.soar
source initialize-game.soar
source move-block.soar
source send-command.soar

# In elaborations_source.soar
source initialize.soar
source compute-costs.soar
source monitor.soar
```

## Documentation Conventions

### Datamap Documentation

Document state structure clearly:

```soar
# Initialize the basic data structures for mastermind
# In this version of mastermind, there are 4 pegs and each peg can take a value from 1 to 6.
# Assume the following data structures in Soar working memory:
# state
#      ^superstate: nil for top-level state
#      ^problem-space: Definition and details of the mastermind problem space
#         ^name: mastermind
#         ^specification: details of the mastermind game specification
#             ^position-values: list of legal peg values (1...6)
#                 ^value [1 2 3 4 5 6]
```

### Production Documentation

Document complex rules:

```soar
# Mark a value as not-possible when it was guessed at this position in a prior turn
# that received 0 black pegs. 0 black pegs means NO values were correct in their
# guessed positions, so this value cannot be correct for this position.
sp {elaborate*peg*not*possible*zero*black*feedback
   ...
}
```

## Common Patterns to Follow

### Consistent State References

```soar
# GOOD: Consistent state reference
(state <s> ^superstate nil)      # Top-level state
(state <s> ^name <problem-space>) # Named problem space

# GOOD: Consistent substate reference
(state <s> ^superstate <ss>)     # Substate
(<ss> ^name <parent-space>)      # Parent problem space
```

### Error Prevention

```soar
# Test all necessary preconditions
(state <s> ^block <block>)
(<block> ^clear yes              # Can be moved
         ^on table)              # Currently on table
(<dest> ^clear yes               # Destination available
        ^type location)          # Valid destination type
```

### Resource Management

```soar
# Check resource availability
(<agent> ^energy { > 10 <energy>})   # Sufficient energy
(<weapon> ^ammo { > 0 <ammo>})       # Ammunition available
(<location> ^capacity { > <current-count> })  # Space available
```

## Best Practices Summary

1. **Consistency:** Use the same patterns throughout your agent
2. **Readability:** Write code that others (and future you) can understand
3. **Documentation:** Comment complex logic and document state structures
4. **Organization:** Group related rules in logical files and directories
5. **Conventions:** Follow established naming and formatting patterns
6. **Verification:** Test that your productions work as intended

These conventions ensure your Soar code is maintainable, readable, and follows community standards.