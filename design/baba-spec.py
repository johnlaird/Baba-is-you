# BaBa: WorldSpec description (statement numbers as in spec/english-input.txt; clauses and assumptions as in spec/spec.md).
# Written from spec/spec.md and environment/INTERFACE.md; no Soar rules were read. The world comes from
# design/make_world.py (one world per level; design/init.world is level 01).
from worldspec_py import *

DIRS = ('up', 'down', 'left', 'right')
K = 2   # longest push chain modelled (A-5, G-1); 3 made the match cost of the effect rules explode (stage 4)


def s(x): return val(sym(x))
def live(x): return has(x, 'gone', 'eq', s('no'))
def word(x, w): return has(x, 'word', 'eq', s(w))
def is_(x, w, p):
    """x has property p: some rule gives x's kind the property word w (spec C-5)."""
    return [rel('prop-of', V(x), V(w)), word(w, p)]
def at(x, c): return rel('at', V(x), V(c))
def TURN(phase): return [obj('t', 'turn'), has('t', 'phase', 'eq', s(phase))]


def push_effects(d):
    """Every YOU thing steps one cell in direction d, pushing a chain of 0..K pushable cells (S9, C-8, A-5)."""
    out = []
    for k in range(K + 1):
        cells = [f'a{i}' for i in range(k + 2)]
        cond = is_('u', 'wu', 'you') + [at('u', 'a0')]
        for i in range(k + 1):
            cond.append(rel('next', H(d), V(cells[i]), V(cells[i + 1])))
        for i in range(1, k + 1):
            cond.append(rel('pushcell', V(cells[i])))
        cond.append(rel('open', V(cells[k + 1])))
        out.append(e_each(cond, e_change('at', [V('u'), V('a0')], 2, V('a1'))))
        for j in range(1, k + 1):
            pj = f'p{j}'
            out.append(e_each(cond + [at(pj, cells[j])] + is_(pj, f'w{pj}', 'push'),
                              e_change('at', [V(pj), V(cells[j])], 2, V(cells[j + 1]))))
    return out


def move_op(d):
    return dict(name=d, params=[], stmts=[8, 9], stepCost=val(num(1)),
                pre=TURN('player') + is_('y', 'wy', 'you'), bind=[obj('t', 'turn')],
                effects=[e_update('t', 'phase', s('shift'))] + push_effects(d),
                report=[text(d)])


MOVER = is_('m', 'wm', 'move')

TASK = task(
  name='baba', title='BaBa (rule-pushing puzzles, from English)', folder='baba', lean_name='baba',
  statements=[
    (1, 'The level is a rectangular grid of cells. Each cell holds zero or more objects.'),
    (2, 'An object is either a thing (bot, wall, rock, flag, water, lava, skull, key, tile, gem) or a word tile.'),
    (3, 'A word is a noun (BOT, WALL, ROCK, FLAG, WATER, LAVA, SKULL, KEY, TILE, GEM), the operator IS or AND, or a property (YOU, WIN, STOP, PUSH, DEFEAT, SINK, HOT, MELT, MOVE).'),
    (4, 'A rule is a line of adjacent word tiles that reads, left to right along a row or top to bottom down a column, a noun, then optionally AND and another noun any number of times, then IS, then a noun or a property, then optionally AND and another noun or property any number of times.'),
    (5, 'The rules are whatever sentences the word tiles currently spell. Moving a word tile can make a rule or break one.'),
    (6, 'A rule "N IS P", where P is a property, gives every thing of kind N that property. Word tiles always have PUSH.'),
    (7, 'A rule "N IS M", where M is a noun, turns every thing of kind N into a thing of kind M, unless the rule "N IS N" also holds.'),
    (8, 'In one turn you choose up, down, left, right or wait.'),
    (9, 'On up, down, left or right, every YOU thing tries to step one cell that way. A step is blocked by the edge of the grid or by a STOP thing that is not PUSH. A PUSH object in the way is pushed one cell the same way, and so on along the line; if anything in that line cannot move, nothing in it moves. A blocked move still uses the turn.'),
    (10, 'After that, every MOVE thing steps one cell in the direction it faces; if it is blocked it turns around and tries once more.'),
    (11, 'Then the rules are read again and every transformation happens.'),
    (12, 'Then, in each cell: a SINK thing and everything else in its cell are destroyed; a YOU thing in a cell with a DEFEAT thing is destroyed; a MELT thing in a cell with a HOT thing is destroyed.'),
    (13, 'You win the level when a YOU thing is in the same cell as a WIN thing.'),
    (14, 'If nothing is YOU, you cannot move anything; you may still undo the last turn or restart the level.'),
    (15, 'The goal is to win the level.'),
    (16, 'Each run plays one level and ends when the environment says the episode is over: a win, or a cap on the number of moves.')],
  world_rels=['at', 'next', 'pattern'],
  derived=[
    # C-4: a sentence N [AND n] IS C [AND C'] read along a row or a column; the pattern slots name the cells (A-12)
    dict(name='rule', vars=['wn', 'wc'], stmts=[4, 5], defn=[
        at('wi', 'ci'), obj('wi', 'item'), word('wi', 'is'), live('wi'),
        rel('pattern', V('cn'), V('ca'), V('ci'), V('cb'), V('cc')),
        at('wn', 'cn'), obj('wn', 'item'), has('wn', 'wclass', 'eq', s('noun')), live('wn'),
        at('wa', 'ca'), obj('wa', 'item'), word('wa', 'and'), live('wa'),
        at('wb', 'cb'), obj('wb', 'item'), word('wb', 'and'), live('wb'),
        at('wc', 'cc'), obj('wc', 'item'), has('wc', 'complement', 'eq', s('yes')), live('wc')]),
    # C-5: o has the property or noun word wc when a rule's subject names o's kind (TEXT for word tiles, S6)
    dict(name='prop-of', vars=['o', 'wc'], stmts=[6], defn=[
        rel('rule', V('wn'), V('wc')), obj('o', 'item'), has('o', 'kind', 'eq', prop('wn', 'word')), live('o')]),
    # S9: a STOP thing that is not PUSH blocks its cell
    dict(name='stopper-at', vars=['c'], stmts=[9], defn=[
        at('o', 'c'), obj('c', 'cell')] + is_('o', 'wq', 'stop') + [none(rel('prop-of', V('o'), V('w2')), word('w2', 'push'))]),
    # S9: a cell whose PUSH objects can be pushed on (nothing in it stops)
    dict(name='pushcell', vars=['c'], stmts=[9], defn=[
        at('p', 'c'), obj('c', 'cell')] + is_('p', 'wq', 'push') + [none(rel('stopper-at', V('c')))]),
    # S9: a cell a step can enter without pushing: nothing PUSH or STOP in it
    dict(name='open', vars=['c'], stmts=[9], defn=[
        obj('c', 'cell'), none(rel('at', V('o'), V('c')), rel('prop-of', V('o'), V('wq')), has('wq', 'solid', 'eq', s('yes')))]),
    # C-6, S7: o turns into the noun wm, unless N IS N holds for its kind
    dict(name='transforms', vars=['o', 'wm'], stmts=[7, 11], defn=[
        rel('rule', V('wn'), V('wm')), has('wm', 'wclass', 'eq', s('noun')), has('wm', 'word', 'ne', prop('wn', 'word')),
        obj('o', 'item'), has('o', 'wclass', 'eq', s('thing')), live('o'), has('o', 'kind', 'eq', prop('wn', 'word')),
        none(rel('rule', V('wx'), V('wy')), has('wx', 'word', 'eq', prop('wn', 'word')), has('wy', 'word', 'eq', prop('wn', 'word')))]),
    # S10: a MOVE thing whose next cell ahead cannot be entered
    dict(name='mover-blocked', vars=['m', 'dd'], stmts=[10], defn=MOVER + [
        obj('dd', 'direction'), has('dd', 'heading', 'eq', prop('m', 'dir')), at('m', 'a'),
        none(rel('next', V('dd'), V('a'), V('b')), rel('open', V('b')))]),
    # S14, C-12: nothing is YOU. The positive prop-of test (word tiles always have PUSH, so some prop-of always holds)
    # keeps lost from holding in the elaboration waves before prop-of is derived (A-14)
    dict(name='lost', vars=['t'], stmts=[14], defn=TURN('player') + [rel('prop-of', V('o2'), V('w2')), none(rel('prop-of', V('o'), V('wq')), word('wq', 'you'))])],
  ops=[move_op(d) for d in DIRS] + [
    dict(name='idle', params=[], stmts=[8], stepCost=val(num(1)), pre=TURN('player'), bind=[obj('t', 'turn')],
         effects=[e_update('t', 'phase', s('shift'))], report=[text('idle (wait)')]),
    # S10, S11 (C-9): MOVE things step (and bounce once), and transformations happen; one operator, since in this
    # model a MOVE step moves no word tile, so the rules it reads are the rules after the player's step (A-6)
    dict(name='resolve', params=[], stmts=[10, 11], monotonic=True, stepCost=val(num(0)),
         pre=TURN('shift'), bind=[obj('t', 'turn')],
         effects=[e_update('t', 'phase', s('settle')),
                  e_each(MOVER + [obj('dd', 'direction'), has('dd', 'heading', 'eq', prop('m', 'dir')), at('m', 'a'),
                                  rel('next', V('dd'), V('a'), V('b')), rel('open', V('b'))],
                         e_change('at', [V('m'), V('a')], 2, V('b'))),
                  e_each([rel('mover-blocked', V('m'), V('dd')), obj('ee', 'direction'), has('ee', 'heading', 'eq', prop('dd', 'opposite')),
                          at('m', 'a'), rel('next', V('ee'), V('a'), V('b')), rel('open', V('b'))],
                         e_change('at', [V('m'), V('a')], 2, V('b'))),
                  e_each([rel('mover-blocked', V('m'), V('dd')), obj('m', 'item')], e_update('m', 'dir', prop('dd', 'opposite'))),
                  e_each([rel('transforms', V('o'), V('wm')), obj('o', 'item')], e_update('o', 'kind', prop('wm', 'word')))],
         report=[text('(turn resolves)')]),
    # S12 (C-9, C-10): destruction, as a gone flag
    dict(name='settle', params=[], stmts=[12], monotonic=True, stepCost=val(num(0)),
         pre=TURN('settle'), bind=[obj('t', 'turn')],
         effects=[e_update('t', 'phase', s('player')),
                  e_each(is_('k', 'wk', 'sink') + [obj('k', 'item'), at('k', 'a'), at('x', 'a'), distinct('k', 'x'), obj('x', 'item'), live('x')],
                         e_update('x', 'gone', s('yes'))),
                  e_each(is_('k', 'wk', 'sink') + [obj('k', 'item'), at('k', 'a'), at('x', 'a'), distinct('k', 'x'), obj('x', 'item'), live('x')],
                         e_update('k', 'gone', s('yes'))),
                  e_each(is_('u', 'wu', 'you') + [obj('u', 'item'), at('u', 'a'), at('k', 'a')] + is_('k', 'wk', 'defeat'),
                         e_update('u', 'gone', s('yes'))),
                  e_each(is_('m', 'wm', 'melt') + [obj('m', 'item'), at('m', 'a'), at('h', 'a')] + is_('h', 'wh', 'hot'),
                         e_update('m', 'gone', s('yes')))],
         report=[text('(objects destroyed)')])],
  goal=ex(*(TURN('player') + is_('y', 'wy', 'you') + [at('y', 'c')] + is_('z', 'wz', 'win') + [at('z', 'c')])), goalStmts=[13, 15],
  failures=[dict(name='no-you', stmts=[14], cond=ex(rel('lost', V('t'))))],
  output={'command': 'command', 'nameAttribute': 'action', 'arguments': [], 'done': ['complete', 'failed', 'error'],
          'success': ['complete'], 'error': ['failed', 'error'], 'applied': 'complete'},
  # A turn costs 1 (the move); resolve and settle cost 0, so iterative deepening on cost counts a turn as one step
  flags=[('cost-metric', 'unit'), ('iterative-step', 'cost'), ('cost-quantum', '1'), ('max-evaluation-depth', '20')],
  assumptions=[
    dict(id='A-1', kind='intent', stmts=[2, 3], text='Tier 1 vocabulary only.'),
    dict(id='A-2', kind='intent', stmts=[1], text='One cell object per grid square, with the static relation next(direction, from, to) between neighbours; the grid edge is the absence of next.'),
    dict(id='A-3', kind='intent', stmts=[9], text='One YOU thing at the start. Several YOU things pushing one another are not modelled exactly (G-4).'),
    dict(id='A-4', kind='intent', stmts=[4], text='Sentences with at most one AND on each side. The noun after a subject AND and the complement before a complement AND are not checked (over-reads a malformed sentence).'),
    dict(id='A-5', kind='intent', stmts=[9], text='Push chains of at most 2 pushable cells (G-1); every level needs at most 2. With 3, the effect rules of the longest chain held 25 MB of partial matches each.'),
    dict(id='A-6', kind='intent', stmts=[9, 10, 11, 12], text='A turn is three operators: the player step (or wait), resolve (MOVE things, then transformations), settle (destruction); the task object turn carries the phase (G-2). MOVE things push nothing in this model.'),
    dict(id='A-7', kind='intent', stmts=[7, 12], text='No object is created or deleted: a destroyed object gets gone yes, and a transformed thing changes its kind in place (G-3).'),
    dict(id='A-8', kind='intent', stmts=[14], text='Undo and restart are not task operators.'),
    dict(id='A-10', kind='intent', stmts=[15], text='Any win (D-3).'),
    dict(id='A-11', kind='intent', stmts=[2, 3, 6], text='Things and word tiles are one type, item, with kind (the noun, or text for a word tile), word, wclass, complement, solid, dir and gone. Pushed objects keep their facing.'),
    dict(id='A-13', kind='intent', stmts=[8], text='Wait is the operator idle, since wait is a reserved operator name (W-NAM-006); the environment takes idle as wait.'),
    dict(id='A-14', kind='intent', stmts=[14], text='Soar derives relations in elaboration waves, so a negated test of a derived relation can hold for a wave before the relation is derived. The losing condition tests positively that prop-of has been derived (some prop-of always holds: TEXT IS PUSH) before it tests that nothing is YOU.'),
    dict(id='A-12', kind='intent', stmts=[4, 6], text='The static relation pattern(noun, and1, is, and2, complement) lists the cells of every sentence shape along a row or column. Phantom cells, which no move reaches, hold a phantom AND for the slots of a sentence without AND, and the phantom sentence TEXT IS PUSH (S6).')])
