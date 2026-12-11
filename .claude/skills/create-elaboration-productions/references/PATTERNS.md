# Elaboration Patterns

Detailed patterns for writing elaboration productions with complete working examples.

## Pattern 1: Derived Computation

Compute a new fact from existing attributes. Common for distances, costs, totals, and metrics.

### Use Case

You have base attributes (position, price, quantity) and need to derive a new value (distance, total cost).

### Template

```soar
sp {elaboration*compute*<result-metric>
   (state <s> ^attribute1 <val1>
              ^attribute2 <val2>
              ^metric-to-compute <result-metric>
   (<val1> ^sub-attr <x>
           ^sub-attr2 <y>)
   -->
   (<s> ^<result-metric> <computed-value>)
}
```

### Example: Bind unique instances of a multiattribute

```soar
# We use < rather than <> to avoid two instantiations for single pair of objects
# Note that the <optype> value is not important, just that <o1> and <o2> have the _same_ type
sp {elaboration*objects*object*unique-pair
   (state <s> ^objects.object <o1> {< <ol> <o2>})
   (<o1> ^type <otype>)
   (<o2> ^type <otype>)
   -->
   (<s> ^unique-pair <up>)
   (<up> ^object <o1> 
         ^object <o2>)
}
```



### Example: Distance Computation

```soar
sp {elaboation*compute*manhattan-distance-to-goal
   (state <s> ^current-position <pos>
              ^goal-location <goal>)
   (<pos> ^x <x1> ^y <y1>)
   (<goal> ^x <x2> ^y <y2>)
   -->
   (<s> ^manhattan-distance-to-goal (+ (abs (- <x1> <x2>))
                                    (abs (- <y1> <y2>))))
}
```

### Example: Total Cost

```soar
sp {elaborations*compute*task*total-cost
   (state <s> ^task <task>)
   (<task> ^labor-hours <hours>
           ^equipment-cost <equip>
           ^hourly-rate <rate>)
   -->
   (<task> ^total-cost (+ (* <hours> <rate>) <equip>))
}
```

### Key Points

- Place all source attributes in LHS conditions
- Use Soar arithmetic functions: `+`, `-`, `*`, `/`, `abs`, `min`, `max`
- Clearly name the result attribute
- Retraction is automatic when source attributes disappear

---

## Pattern 2: Status Marking

Mark when a condition is satisfied. Used to flag achievements, state changes, and thresholds.

### Use Case

You need a boolean flag indicating that a condition has been met (goal achieved, resource depleted, threshold crossed).

### Template

```soar
sp {elaboration*mark*<condition>*target-met*true
   (state <s> ^attribute <val>
              ^world.attribute.value <target>)
   (<val> ^target-value <target>)
   -->
   (<val> ^target-value-met true)
}
```

### Example: Low Resources

```soar
sp {elaboration*energy-level*low
   (state <s> ^energy-level <el>)
   (<el> ^value {< <thresh> <val>}
         ^low-energy-threshold 20)
   -->
   (<el> ^low-energy true)
}
```

### Key Points

- Use numeric comparisons (`>`, `<`, `>=`, `<=`) in conditions
- Boolean values are typically `true` or `false`
- Condition-based tests use `{...}` syntax
- Flag automatically retracts when condition becomes false

---

## Pattern 3: Aggregation/Collection

Aggregate multiple working memory elements. Used to count items, collect related data, or summarize groups.

### Use Case

Multiple WMEs exist in working memory and you need to count them or collect their data.

### Template

```soar
sp {TBD
}
```

### Key Points

- Each matching WME creates one entry in the aggregation
- Use `{-(...)}` (negation) to exclude items with certain properties
- Create structured results as IDs with sub-attributes
- Soar's chunking aggregates these automatically

---

## Pattern 4: Conditional Elaboration

Add elaboration based on state context. Used when computation depends on multiple factors.

### Use Case

Derive a fact only when multiple conditions are true.

### Template

```soar
sp {elaborations*<action>*when*<condition>
   (state <s> ^attribute1 <val1>
              ^attribute2 <val2>
              ^attribute3 <val3>)
   (<val1> ^sub-attr <x>)
   ({<x> > 50})
   -->
   (<s> ^<result> <value>)
}
```

### Example: Priority Assignment

```soar
sp {elaborations*mark*urgent*task
   (state <s> ^task <task>
              ^system-status <status>
              ^time-available <time>)
   (<task> ^deadline <deadline>)
   (<status> ^critical true)
   ({<deadline> < <time>})
   -->
   (<task> ^urgency extreme)
}
```

### Example: Resource Availability

```soar
sp {elaborations*mark*resources*available
   (state <s> ^budget <budget>
              ^planned-expenses <expenses>
              ^contingency-reserve <reserve>)
   ({(+ <expenses> <reserve>) < <budget>})
   -->
   (<s> ^can-allocate-resources true)
}
```

### Key Points

- Test multiple independent conditions
- Use numeric tests for threshold decisions
- Result reflects combination of factors
- Clear naming shows the conditional logic

---

## Pattern 5: Initialization

Set up initial state structure at agent startup. Used to create base structures the agent will build upon.

### Use Case

When the agent starts or enters a new state, initialize required working memory structure.

### Template

```soar
sp {elaborations*initialize*<component>
   (state <s> -^<component>)
   -->
   (<s> ^<component> <new-id>)
   (<new-id> ^initialized true)
}
```

### Example: Initialize Game State

```soar
sp {elaborations*initialize*game*board
   (state <s> -^board)
   -->
   (<s> ^board <board-id>)
   (<board-id> ^rows 8
               ^columns 8
               ^initialized true)
}
```

### Example: Initialize Player Stats

```soar
sp {elaborations*initialize*player*stats
   (state <s> ^player <player>
              -{(<player> ^health)})
   -->
   (<player> ^health 100
             ^energy 100
             ^status active)
}
```

### Key Points

- Use negative test `{-^attr}` to check initialization hasn't happened
- Initialize all required sub-attributes
- Add `initialized true` flag for clarity
- Run once per state change

---

## Pattern 6: Chained Elaborations

Create elaborations that depend on other elaborations. Use carefully to avoid circular dependencies.

### Use Case

One elaboration provides input to another (e.g., compute distance, then assess if close).

### Template

```soar
sp {elaborations*compute*distance
   (state <s> ^pos1 <p1> ^pos2 <p2>)
   --> (<s> ^distance <dist>)
}

sp {elaborations*assess*proximity
   (state <s> ^distance <dist>)
   ({<dist> < 10})
   --> (<s> ^nearby true)
}
```

### Example: Processing Pipeline

```soar
# Step 1: Normalize sensor reading
sp {elaborations*normalize*sensor
   (state <s> ^sensor-raw <raw>)
   -->
   (<s> ^sensor-normalized (* <raw> 0.95))
}

# Step 2: Apply threshold
sp {elaborations*mark*sensor*active
   (state <s> ^sensor-normalized <norm>)
   ({<norm> > 50})
   -->
   (<s> ^sensor-triggered true)
}
```

### Key Points

- Keep dependency chains shallow (2-3 levels maximum)
- Avoid circular dependencies (A→B→A)
- Test the full chain with trace to verify correct firing order
- Document dependencies in comments

---

## Testing Your Elaborations

### Checklist

- [ ] Does the rule fire when expected? (use `trace 2`)
- [ ] Does it retract when conditions become false?
- [ ] Do all RHS variables come from the LHS?
- [ ] Are there no circular dependencies?
- [ ] Is there only ONE elaboration computing this value?

### Debug Commands

```
trace 2                    # See all rule firings
print --operator           # View current state
watch -elaborations        # Watch elaboration memory
print -v <attr>            # View specific attribute
```
