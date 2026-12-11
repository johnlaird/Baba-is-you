---
name: create-operator-productions
description: Specialized guide for writing operator productions in Soar agents. Use this skill when creating operator proposal and application rules that enable agents to perform actions and modify state. Covers proposal conditions, operator parameters, application effects, naming conventions, and common patterns. For basic Soar syntax and style conventions, see the soar-style-conventions skill.
license: Proprietary. LICENSE.txt has complete terms
---

# Create Operator Productions

**Note:** This skill focuses on creating rules than implement operators in Soar. Refer to the **soar-style-conventions** skill for Soar syntax, production-naming conventions, and formatting rules. Refer to the **create-preference-productions** skill when writing rules that define selection criteria for proposed operator(s).

## About Operators

Operators in Soar represent the agent's executable actions. The operator lifecycle consists of three phases:
1. **Proposal** — Identify which operators are applicable in the current state. (Often also called "candidates" or "proposed operators"). Operators are generally proposed whenever they can be applied (selection rules evaluate if an operator _should_ be applied.)
2. **Selection** — Choose among proposed operators (via preference productions)
3. **Application** — Execute the chosen operator's effects on working memory(including issuing output commands)

This skill covers creating the rules that propose and apply operators. See the **create-preference-productions** skill for operator selection and preference rule patterns.

### Operator Structure

An operator is a Soar WME object on the state with:
- **name:** short string that outlines what the operator does
- **attributes:** parameters or bindings needed for execution
- **preferences:** An indicator in Soar's preference memory about the desirability of selecting the operator

Operator productions in Soar are rules that enable agents to **take actions and modify state**. They come in two primary types:

1. **Proposal rules** (`propose*`) - Suggest operators when conditions are met. 
2. **Application rules** (`apply*`) - Execute operator effects when the operator is selected. 

Key characteristics:
- **Proposal rules** Operator proposals fire in Soar's elaboration phase to indicate a candidate. These rules create operator instances in Soar's working memory as `(state <s> ^operator <op> +)` (the `+` indicates the candidate is acceptable)
- **Application rules** Operator applications fire in Soar's application phase. Applications test the selected operator: `^operator <op>` and modify working memory. Operator applications are the only rule that can make non-monotonic changes to Soar's state. Additionally, operator effects are persistent (they stay in memory until they are explicitly removed)
- Operators represent the agent's **decision-making capabilities**
- Generally, an operator should make a change to the state that causes the proposal to longer match. That is, the proposal expresses a situation where the operator's action could be made and, once the operator is executed (its applications have fired), the state should have changed so that the instantiated operator proposal no longer matches. In Soar, proposals are subject to a JTMS and will be automatically retracted. This pattern (test something in the proposal that will be modified/changed by the application) is central to the implementation of all operators.

## When to Write Operators

Create operators when your agent needs to:

- **Perform actions** - Move, pick up objects, send commands to environment. 
- **Persistently Modify state** - Change object properties, update counters, set flags. 
- **Take Mental Actions** - Produce internal representations of the state (e.g., to support planning, retrospection, etc.) 
- **Initialize systems** - Set up problem spaces, create initial data structures
- **Communicate** - Send output to environment, including communicative acts (such as a message to the user)

**NOT operators:**
- Deriving facts from existing state (use elaboration rules)
- Compute relations that should be updated autommatically as conditions change (use elaboration rules)
- Expressing operator preferences beyond acceptable (future preference skill)

## Core Principles

### 1. Clear Proposal Conditions
Proposal rules should test for **necessary and sufficient** conditions:

```soar
# GOOD: Clear, specific conditions
sp {propose*move*block
   (state <s> ^name blocks-world
              ^block <block>
              ^location <dest>)
   (<block> ^on table
            ^clear yes)
   (<dest> ^clear yes
           ^type block)
-->
   (<s> ^operator <op> +)
   (<op> ^name move-block
         ^block <block>
         ^destination <dest>)
}
```

### 2. Parameterized Operators
Include all necessary information in the operator structure:

```soar
# GOOD: Operator contains all parameters needed for application
(<op> ^name move-block
      ^block <block>        # What to move
      ^destination <dest>)  # Where to move it
```

### 3. Complete Application Effects
Application rules should implement the **complete semantics** of the operator:

```soar
# Apply rule implements full move-block semantics
sp {apply*move*block
   (state <s> ^operator <op>)
   (<op> ^name move-block
         ^block <block>
         ^destination <dest>)
   (<block> ^on <old-loc>)
-->
   # Remove block from old location
   (<block> ^on <old-loc> - <dest>)
   (<old-loc> ^clear yes)
   # Place block on new location
   (<dest> ^clear yes - no)
}
```

## Naming Conventions

> **See soar-style-conventions skill** for complete naming, formatting, and syntax guidelines.

Operator rules should follow these patterns:
- **Proposal rules:** `propose*<operator-name>` or `<problem-space>*propose*<operator-name>`
- **Application rules:** `apply*<operator-name>` or `<problem-space>*apply*<operator-name>`
- **Operator names:** Use descriptive action verbs (`move-block`, `fill-jug`, `initialize-game`)

Examples:
```soar
sp {propose*initialize*mastermind}     # Initialization operator
sp {blocks*propose*move*block}         # Problem-space specific
sp {apply*send*guess}                  # Application rule
```

## Writing Operators

### Step 1: Define the Action
What should the operator accomplish?
- Move a block from one location to another
- Initialize the game state
- Send a command to the environment
- Update a score or counter

### Step 2: Identify Proposal Conditions
When should this operator be proposed?
- What state must exist?
- What objects must be available?
- What constraints must be satisfied?

### Step 3: Design Operator Parameters
What information does the application rule need?
- Which objects to operate on
- Target locations or values
- Any additional constraints or options

### Step 4: Write Proposal Rule

> **See soar-style-conventions skill** for detailed formatting and syntax rules.

Create the `propose*` rule with:
- Clear conditions testing for necessary state
- Operator instantiation with `^operator <op> +`
- Complete parameter structure

### Step 5: Write Application Rule(s)
Create `apply*` rules that:
- Match the selected operator
- Implement complete operator semantics
- Handle all state changes 
- Make sure that the operator application makes a change to the state that will result in the proposal retracting

### Step 6: Test and Verify
Ensure your operator:
- [ ] Proposes only when appropriate
- [ ] Includes all necessary parameters
- [ ] Implements complete application semantics
- [ ] Handles edge cases properly

## Common Patterns

See [PATTERNS.md](references/PATTERNS.md) for detailed examples of:

1. **Simple Action Operators** - Basic state modifications
2. **Parameterized Operators** - Operators with multiple parameters
3. **Initialization Operators** - Setting up problem spaces and initial state
4. **Environment Interface Operators** - Sending commands to external systems
5. **Conditional Operators** - Different proposals based on state context

Each pattern includes complete working examples with both proposal and application rules.

## Anti-Patterns to Avoid

See [ANTI_PATTERNS.md](references/ANTI_PATTERNS.md) for detailed guidance on:

1. Missing or incomplete proposal conditions
2. Operators without necessary parameters
3. Incomplete application semantics
4. State inconsistencies after application
5. Overloaded operators (doing too much)

## File Organization

> **See soar-style-conventions skill** for complete file organization guidelines.

## References

- **Soar Manual**: Chapters on operator proposal, selection, and application
- **Problem Space Computational Model**: Understanding Soar's decision cycle
- **Working Memory Changes**: How operators modify agent state

---