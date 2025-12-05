from collections import defaultdict
from typing import List, Set, Dict, Tuple, Optional

class GrammarException(Exception):
    pass

class Grammar:
    """
    Класс грамматики.
    Позволяет задавать грамматику через исходный код (методы),
    не завися от ввода с консоли.
    """
    def __init__(self, non_terminals: Set[str], terminals: Set[str], start_symbol: str):
        self.non_terminals = non_terminals
        self.terminals = terminals
        self.start_symbol = start_symbol
        self.rules: Dict[str, List[List[str]]] = defaultdict(list)

    def add_rule(self, left: str, right: List[str]):
        """Добавление правила через код."""
        for sym in right:
            if sym not in self.non_terminals and sym not in self.terminals:
                pass
        self.rules[left].append(right)

class CNFConverter:
    @staticmethod
    def to_cnf(grammar: Grammar) -> Tuple[Grammar, bool]:
        new_g = Grammar(set(grammar.non_terminals), set(grammar.terminals), grammar.start_symbol)
        new_g.rules = defaultdict(list, {k: [list(r) for r in v] for k, v in grammar.rules.items()})
        
        nullable = CNFConverter._find_nullable(new_g)
        empty_word_allowed = grammar.start_symbol in nullable
        CNFConverter._eliminate_epsilon(new_g, nullable)
        
        CNFConverter._eliminate_unit(new_g)
        
        CNFConverter._binalize_and_isolate(new_g)
        
        return new_g, empty_word_allowed

    @staticmethod
    def _find_nullable(g: Grammar) -> Set[str]:
        nullable = set()
        for head, bodies in g.rules.items():
            for body in bodies:
                if len(body) == 0:
                    nullable.add(head)
        changed = True
        while changed:
            changed = False
            for head, bodies in g.rules.items():
                if head in nullable: continue
                for body in bodies:
                    if all(sym in nullable for sym in body):
                        nullable.add(head)
                        changed = True
                        break
        return nullable

    @staticmethod
    def _eliminate_epsilon(g: Grammar, nullable: Set[str]):
        new_rules = defaultdict(list)
        for head, bodies in g.rules.items():
            for body in bodies:
                if len(body) == 0: continue
                indices = [i for i, sym in enumerate(body) if sym in nullable]
                for pattern in range(1 << len(indices)):
                    subset_indices = set()
                    temp = pattern
                    for i in range(len(indices)):
                        if (temp >> i) & 1: subset_indices.add(indices[i])
                    new_body = []
                    for i, sym in enumerate(body):
                        if i in indices and i not in subset_indices: continue
                        new_body.append(sym)
                    if len(new_body) > 0 and new_body not in new_rules[head]:
                        new_rules[head].append(new_body)
        g.rules = new_rules

    @staticmethod
    def _eliminate_unit(g: Grammar):
        unit_pairs = defaultdict(set)
        for nt in g.non_terminals: unit_pairs[nt].add(nt)
        for nt in g.non_terminals:
            stack = [nt]
            visited = {nt}
            while stack:
                curr = stack.pop()
                if curr != nt: unit_pairs[nt].add(curr)
                for body in g.rules.get(curr, []):
                    if len(body) == 1 and body[0] in g.non_terminals and body[0] not in visited:
                        visited.add(body[0])
                        stack.append(body[0])
        new_rules = defaultdict(list)
        for head, reachables in unit_pairs.items():
            for reachable in reachables:
                for body in g.rules[reachable]:
                    if len(body) == 1 and body[0] in g.non_terminals: continue
                    if body not in new_rules[head]: new_rules[head].append(body)
        g.rules = new_rules

    @staticmethod
    def _binalize_and_isolate(g: Grammar):
        term_mapping = {}
        new_cnt = 0
        def get_term_nt(t):
            nonlocal new_cnt
            if t in term_mapping: return term_mapping[t]
            new_nt = f"T_GEN_{t}_{new_cnt}"
            new_cnt += 1
            g.non_terminals.add(new_nt)
            g.rules[new_nt].append([t])
            return new_nt

        final_rules = defaultdict(list)
        queue = []
        for h, bodies in g.rules.items():
            for body in bodies: queue.append((h, body))
        g.rules = final_rules 

        while queue:
            head, body = queue.pop(0)
            if len(body) == 1:
                final_rules[head].append(body)
                continue
            if len(body) == 2:
                new_body = [get_term_nt(s) if s in g.terminals else s for s in body]
                final_rules[head].append(new_body)
                continue
            first = get_term_nt(body[0]) if body[0] in g.terminals else body[0]
            new_nt = f"Z_GEN_{new_cnt}"
            new_cnt += 1
            g.non_terminals.add(new_nt)
            final_rules[head].append([first, new_nt])
            queue.append((new_nt, body[1:]))

class ParsingAlgorithm:
    def fit(self, grammar: Grammar): raise NotImplementedError
    def predict(self, word: str) -> bool: raise NotImplementedError

class CYKParser(ParsingAlgorithm):
    def __init__(self):
        self.cnf_grammar: Optional[Grammar] = None
        self.empty_word_allowed = False
        self.terminal_rules = defaultdict(list)
        self.binary_rules = defaultdict(list)

    def fit(self, grammar: Grammar):
        if grammar.start_symbol not in grammar.non_terminals:
            raise GrammarException(
                f"Start symbol '{grammar.start_symbol}' is not in NonTerminals set: {grammar.non_terminals}"
            )

        self.cnf_grammar, self.empty_word_allowed = CNFConverter.to_cnf(grammar)
        self.terminal_rules.clear()
        self.binary_rules.clear()
        for head, bodies in self.cnf_grammar.rules.items():
            for body in bodies:
                if len(body) == 1 and body[0] in self.cnf_grammar.terminals:
                    self.terminal_rules[body[0]].append(head)
                elif len(body) == 2:
                    self.binary_rules[(body[0], body[1])].append(head)

    def predict(self, word: str) -> bool:
        n = len(word)
        if n == 0: return self.empty_word_allowed
        for char in word:
            if char not in self.cnf_grammar.terminals: return False

        dp = [[set() for _ in range(n)] for _ in range(n + 1)]

        for i in range(n):
            char = word[i]
            if char in self.terminal_rules:
                for nt in self.terminal_rules[char]: dp[1][i].add(nt)

        for length in range(2, n + 1):
            for i in range(n - length + 1):
                for k in range(1, length):
                    left = dp[k][i]
                    right = dp[length - k][i + k]
                    if not left or not right: continue
                    for B in left:
                        for C in right:
                            if (B, C) in self.binary_rules:
                                for A in self.binary_rules[(B, C)]:
                                    dp[length][i].add(A)
        
        return self.cnf_grammar.start_symbol in dp[n][0]
