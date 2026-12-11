# Anti-Patterns in Operator Productions

Common mistakes to avoid when writing operator rules, with explanations and corrections.

## Anti-Pattern 1: Missing or Incomplete Proposal Conditions

Proposing operators without testing all necessary preconditions leads to invalid applications.

### The Problem

```soar
# BAD: Missing important conditions
sp {propose*move*block*incomplete
   (state <s> ^name blocks-world
              ^block <block>)
-->
   (<s> ^operator <op> +)
   (<op> ^name move-block
         ^block <block>)
}
```

This proposes moving blocks without checking:
- Is the block clear (can it be picked up)?
- Where should it be moved?
- Is the destination valid?

### Why It's Wrong

1. **Invalid Applications**: Operator may be selected when it cannot be properly applied
2. **Runtime Errors**: Application rules may not match or may create inconsistent state
3. **Poor Decision Making**: Agent wastes time considering invalid options

### The Fix

Test all necessary preconditions and provide complete parameters:

```soar
# GOOD: Complete preconditions and parameters
sp {propose*move*block*complete
   (state <s> ^name blocks-world
              ^block <block>
              ^location <dest>)
   (<block> ^clear yes        # Block can be moved
            ^on { <> <dest> <current>})  # Not already at destination
   (<dest> ^clear yes         # Destination is available
           ^type location)    # Destination is valid
-->
   (<s> ^operator <op> +)
   (<op> ^name move-block
         ^block <block>
         ^destination <dest>
         ^from <current>)     # Complete parameter set
}
```

---

## Anti-Pattern 2: Operators Without Necessary Parameters

Creating operators that lack the information needed for proper application.

### The Problem

```soar
# BAD: Insufficient parameters
sp {propose*send*message*bad
   (state <s> ^name communication
              ^message-queue <queue>)
   (<queue> ^message <msg>)
   (<msg> ^unsent true)
-->
   (<s> ^operator <op> +)
   (<op> ^name send-message)  # Missing: which message? to whom?
}

# Application rule will apply for _any_ unsent message, not just the one message chosen by the operator
sp {apply*send*message*bad
   (state <s> ^operator <op>
              ^message-queue.message <msg>
              ^io.output-link <ol>)
   (<msg> ^unsent true)
   (<op> ^name send-message)
-->
   (<ol> ^command <oc>)
   (<oc> ^send-message <msg>)
   (<msg> ^status unsent - sent)
}
```

### Why It's Wrong

1. **Incomplete Specification**: Apply rules do not have access to what was tested in the specific selected proposal
2. **Non-deterministic Behavior**: Results depend on arbitrary message ordering

### The Fix

Include all necessary parameters in the operator structure:

```soar
# GOOD: Complete parameters
sp {propose*send*message*good
   (state <s> ^name communication
              ^message-queue <queue>)
   (<queue> ^message <msg>)
   (<msg> ^recipient <recipient>
          ^status unsent)
-->
   (<s> ^operator <op> +)
   (<op> ^name send-message
         ^message <msg>
         ^recipient <recipient>)
}

# Application rule has all needed information
sp {apply*send*message*good
   (state <s> ^operator <op>
              ^io.output-link <ol>)
   (<op> ^name send-message
         ^message <msg>
         ^recipient <recipient>)
   (<msg> ^content <content>)
-->
   (<ol> ^command <cmd>)
   (<cmd> ^send-message <sm)
   (<sm>  ^recipient <recipient>
          ^content <content>)
   (<msg> ^status unsent - sent)
}
```

---

## Anti-Pattern 3: Incomplete Application Semantics

Apply rules that don't implement the complete meaning of the operator.

### The Problem

```soar
# BAD: Incomplete application - only adds, doesn't clean up
sp {apply*move*block*incomplete
   (state <s> ^operator <op>)
   (<op> ^name move-block
         ^block <block>
         ^destination <dest>)
-->
   (<block> ^on <dest>)       # Adds new location
   (<dest> ^clear no)         # Blocks destination
   # Missing: remove old location, update old location's clear status
}
```

This leaves the block in two places at once and doesn't update the original location.

### Why It's Wrong

1. **State Inconsistency**: Working memory contains contradictory information
2. **Resource Leaks**: Objects remain allocated/blocked when they should be freed
3. **Cascade Errors**: Other rules may make incorrect decisions based on inconsistent state

### The Fix

Implement the complete semantics of the action:

```soar
# GOOD: Complete application semantics
sp {apply*move*block*complete
   (state <s> ^operator <op>)
   (<op> ^name move-block
         ^block <block>
         ^destination <dest>
         ^from <old-loc>)
   (<block> ^on <old-loc>)
-->
   # Complete move operation
   (<block> ^on <old-loc> - <dest>)    # Move block
   (<old-loc> ^clear no - yes)         # Free old location
   (<dest> ^clear yes - no)            # Block new location
   # Could add: update stack heights, notify other systems, etc.
}
```

---

## Anti-Pattern 4: Overloaded Operators

Operators that try to do too many different things in one action.

### The Problem

```soar
# BAD: Operator does too much
sp {propose*mega*action
   (state <s> ^game-state <gs>)
   (<gs> ^turn player)
-->
   (<s> ^operator <op> +)
   (<op> ^name mega-action)
}

sp {apply*mega*action
   (state <s> ^operator <op>
              ^player <player>
              ^board <board>
              ^score <score>)
   (<op> ^name mega-action)
-->
   # Does too many unrelated things:
   (<player> ^energy 100)              # Heal player
   (<board> ^reset true)               # Reset board
   (<score> ^multiplier 2)             # Change scoring
   (<s> ^turn player - computer)       # Change turn
   (write |Game reset and healed|)     # Print message
}
```

### Why It's Wrong

1. **Poor Modularity**: Hard to reuse individual pieces of functionality
2. **Debugging Complexity**: Difficult to isolate which part is causing problems
3. **Inflexible**: Can't perform just one part of the action when needed
4. **Testing Difficulty**: Hard to verify each piece works correctly

### The Fix

Break into focused, single-purpose operators:

```soar
# GOOD: Focused operators
sp {propose*heal*player
   (state <s> ^player <player>)
   (<player> ^health { < 100 })
-->
   (<s> ^operator <op> +)
   (<op> ^name heal-player)
}

sp {propose*reset*board
   (state <s> ^board <board>)
   (<board> ^needs-reset yes)
-->
   (<s> ^operator <op> +)
   (<op> ^name reset-board)
}

sp {propose*change*turn
   (state <s> ^turn <current-turn>
              ^action-complete yes)
-->
   (<s> ^operator <op> +)
   (<op> ^name change-turn
         ^from <current-turn>)
}

# Each apply rule implements one focused action
sp {apply*heal*player
   (state <s> ^operator <op>
              ^player <player>)
   (<op> ^name heal-player)
-->
   (<player> ^health 100)
}
```

---

## Anti-Pattern 5: Circular Operator Dependencies

Creating operators that depend on each other in ways that create deadlocks or infinite loops.

### The Problem

```soar
# BAD: Operators that depend on each other circularly
sp {propose*prepare*action
   (state <s> ^action-ready no)
-->
   (<s> ^operator <op> +)
   (<op> ^name prepare-action)
}

sp {apply*prepare*action
   (state <s> ^operator <op>)
   (<op> ^name prepare-action)
-->
   (<s> ^action-ready no - yes
        ^needs-cleanup yes)    # Creates need for cleanup
}

sp {propose*cleanup*action
   (state <s> ^needs-cleanup yes)
-->
   (<s> ^operator <op> +)
   (<op> ^name cleanup-action)
}

sp {apply*cleanup*action
   (state <s> ^operator <op>)
   (<op> ^name cleanup-action)
-->
   (<s> ^needs-cleanup yes - no
        ^action-ready yes - no)    # Makes prepare needed again!
}
```

### Why It's Wrong

1. **Infinite Loops**: Operators keep enabling each other
2. **No Progress**: Agent gets stuck in cycles without achieving goals
3. **Resource Waste**: Computational cycles spent on useless actions

### The Fix

Design operators with clear preconditions and terminal states:

```soar
# GOOD: Clear progression with terminal conditions
sp {propose*prepare*action
   (state <s> ^task <task>
              ^action-ready no)
   (<task> ^status started        # Only when task is active
           ^prepared no)          # And not already prepared
-->
   (<s> ^operator <op> +)
   (<op> ^name prepare-action)
}

sp {apply*prepare*action
   (state <s> ^operator <op>
              ^task <task>)
   (<op> ^name prepare-action)
-->
   (<s> ^action-ready no - yes)
   (<task> ^prepared no - yes)    # Mark task as prepared
}

sp {propose*execute*action
   (state <s> ^task <task>
              ^action-ready yes)
   (<task> ^prepared yes
           ^executed no)          # Only execute once
-->
   (<s> ^operator <op> +)
   (<op> ^name execute-action)
}

sp {apply*execute*action
   (state <s> ^operator <op>
              ^task <task>)
   (<op> ^name execute-action)
-->
   (<task> ^executed no - yes)
   (<s> ^action-ready yes - no)   # Task complete, no more actions needed
}
```

---

## Summary Checklist

When writing operators, avoid:

- [ ] **Incomplete proposal conditions** - Test all necessary preconditions
- [ ] **Missing parameters** - Include all information needed for application
- [ ] **Incomplete application semantics** - Implement the full meaning of the action
- [ ] **Overloaded operators** - Keep operators focused on single actions
- [ ] **Environment commands without state updates** - Update internal state to match external actions
- [ ] **Circular dependencies** - Ensure operators have clear terminal conditions
- [ ] **Resource conflicts** - Check for resource availability before proposing
- [ ] **State inconsistencies** - Maintain working memory consistency after application

**Keep operators atomic, complete, and well-parameterized** for reliable agent behavior.