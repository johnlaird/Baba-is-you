# Operator Production Patterns

Common patterns for writing effective operator proposal and application rules, with working examples from Soar agents.

## Pattern 1: Simple Action Operators

Basic operators that perform straightforward state modifications.

### Example: Fill Jug

```soar
# Proposal: Suggest filling when jug is picked up but not filled
sp {fill*propose*fill*jug
   (state <s> ^name fill
              ^jug <j>)
   (<j> ^picked-up yes
       -^filled-jug yes)
-->
   (<s> ^operator <op> + =)
   (<op> ^name fill-jug)
}

# Application: Mark jug as filled
sp {apply*fill*jug
   (state <s> ^operator <op>
              ^jug <j1>)
   (<op> ^name fill-jug)
-->
   (<j1> ^filled-jug yes)
}
```

---

## Pattern 2: Parameterized Operators

Operators that work with specific objects or values, requiring parameters.

### Example: Move Block

```soar
# Proposal: Move any clear block to any clear destination
sp {blocks*propose*move*block*any-destination
   (state <s> ^name blocks-world
              ^block <block>
              ^block <dest>)
   (<block> ^clear yes
            ^name <block-name>)
   (<dest> ^clear yes
           ^name { <> <block-name> <dest-name> })
-->
   (<s> ^operator <op> +)
   (<op> ^name move-block
         ^moving-block <block>
         ^destination <dest>)
}

# Application: Update block positions and clear status
sp {apply*move*block
   (state <s> ^operator <op>)
   (<op> ^name move-block
         ^moving-block <block>
         ^destination <dest>)
   (<block> ^on <old-pos>)
-->
   # Move the block
   (<block> ^on <old-pos> - <dest>)
   # Update clear status
   (<old-pos> ^clear yes)
   (<dest> ^clear yes - no) # Destination is no longer clear, so remove yes and add no
}
```

---

## Pattern 3: Initialization Operators

Operators that set up problem spaces and initial state structures.

### Example: Initialize Left-Right Game

```soar
# Proposal: Initialize when no name is set
sp {propose*initialize*left-right
   (state <s> ^superstate nil
             -^problem-space.name)
-->
   (<s> ^operator <o> +)
   (<o> ^name initialize-left-right)
}

# Application: Set up game state and available actions
sp {apply*initialize*left-right
   (state <s> ^operator <op>)
   (<op> ^name initialize-left-right)
-->
   (<s> ^problem-space.name left-right
        ^direction <d1> <d2>
        ^location start)
   (<d1> ^name left ^reward -1)
   (<d2> ^name right ^reward 1)
}
```

---

## Pattern 4: Environment Interface Operators

Operators that communicate with external systems or environments.

### Example: Move with Output

```soar
# Proposal: Move in any available direction
sp {left-right*propose*move
   (state <s> ^name left-right
              ^direction <d>
              ^location <loc>)
   (<d> ^name <dir>)
-->
   (<s> ^operator <op> +)
   (<op> ^name move
         ^dir <dir>)
}

# Application: Send output command (successful command will cause agent to move and location to change,
# resulting in retraction of the proposal.
sp {apply*move
   (state <s> ^operator <op>
              ^io.output-link <ol>)
   (<op> ^name move
         ^dir <dir>)
-->
   (<ols> ^command <oc>) 
   (<oc> ^move <dir>)
}
```

---

## Pattern 5: Conditional Operators

Operators with different proposal conditions based on state context.

### Example: Move Tile (Context-Sensitive)

```soar
# Proposal: Move tile to adjacent blank space
sp {eight*propose*move*tile
   (state <s> ^name eight-puzzle
              ^blank-cell <blank>
              ^binding <b>)
   (<blank> ^cell <adjacent>)  # Blank can move to adjacent
   (<b> ^tile <tile> ^cell <adjacent>)  # Tile in adjacent position
-->
   (<s> ^operator <op> +)
   (<op> ^name move-tile
         ^tile-cell <adjacent>
         ^blank-cell <blank>)
}

# Application: Swap tile and blank positions
sp {eight*apply*move*tile
   (state <s> ^operator <op>
              ^binding <b1> { <> <b1> <b2>}
              ^blank-cell <blank-pos>)
   (<op> ^name move-tile
         ^tile-cell <tile-pos>
         ^blank-cell <blank-pos>)
   (<b1> ^tile <t1> ^cell <blank-pos>)
   (<b2> ^tile <t2> ^cell <tile-pos>)
-->
   (<s> ^blank-cell <blank-pos> - <tile-pos>)
   (<b1> ^tile <t1> - <t2>)
   (<b2> ^tile <t2> - <t1>)
}
```
---

## Best Practices Summary

1. **Clear Proposal Conditions**: Test all necessary preconditions
2. **Complete Parameters**: Include all information needed for application
3. **Atomic Actions**: Each operator should represent one logical action (avoid side effects by changing non-related WME items)
4. **Operator Effect Causes Proposal Retraction**: Operator applications should change the state so that the proposal no longer applies. This can be direct (change WM) or indirect via an output command that will cause a change in the environment.
4. **Consistent Naming**: Use verb-noun patterns for operator names
5. **State Cleanup**: Ensure application rules maintain state consistency
6. **Resource Management**: Check for resource availability in proposals
7. **Error Prevention**: Test for edge cases and invalid states

These patterns provide the foundation for most operator implementations in Soar agents. Choose the pattern that best fits your operator's purpose and customize as needed.