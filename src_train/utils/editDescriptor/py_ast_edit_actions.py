import sys
import os

pwd = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(pwd, ".."))

from editDescriptor.tree_edit_distance import distance, Operation
from typing import List

from graphviz import Digraph

import ast
import astor
import copy
import Levenshtein

DEBUG = False


def get_children(node: ast.AST) -> List[ast.AST]:
    if body := getattr(node, "body", None):
        return body
    else:
        return []


def ast_node_eq(node1: ast.AST, node2: ast.AST) -> bool:
    """
    Check if two AST nodes are equal
    """

    return recover_code_with_ellipsis(node1) == recover_code_with_ellipsis(node2)


def update_cost(a: ast.AST, b: ast.AST) -> int:
    """
    Cost function for updating two AST nodes
    """
    # the update between two nodes with different levels is not allowed
    # NOTE: this may cause the distance not the best actually but it can prevent bugs in the level analysis
    if a.level != b.level:
        return int(1e9)
    # Define groups of similar node types that humans might reasonably convert between
    similar_type_groups = [
        # Loop constructs
        {ast.For, ast.While},
        # Conditional constructs
        {ast.If, ast.IfExp},
        # Comparison operators
        {
            ast.Eq,
            ast.NotEq,
            ast.Lt,
            ast.LtE,
            ast.Gt,
            ast.GtE,
            ast.Is,
            ast.IsNot,
            ast.In,
            ast.NotIn,
        },
        # Boolean operators
        {ast.And, ast.Or},
        # Arithmetic operators
        {ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow},
        # Unary operators
        {ast.UAdd, ast.USub, ast.Not, ast.Invert},
        # Function-related nodes
        {ast.FunctionDef, ast.AsyncFunctionDef},
        # Context managers
        {ast.With, ast.AsyncWith},
        # Comprehensions
        {ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp},
    ]
    # the update between two nodes with different types is not allowed
    if a.__class__ == b.__class__:
        pass
    else:
        for group in similar_type_groups:
            if a.__class__ in group and b.__class__ in group:
                break
        else:
            return int(1e9)
    return Levenshtein.distance(
        recover_code_with_ellipsis(a), recover_code_with_ellipsis(b)
    )


def insert_cost(node: ast.AST) -> int:
    """
    Cost function for inserting an AST node
    """
    return len(recover_code_with_ellipsis(node))


def remove_cost(node: ast.AST) -> int:
    """
    Cost function for removing an AST node
    """
    return len(recover_code_with_ellipsis(node))


def recover_code_with_ellipsis(node, body=False):
    """
    Recovers the code corresponding to the given AST node and replaces its body with '...'.

    :param node: An AST node (e.g., ast.FunctionDef, ast.ClassDef, etc.)
    :return: A string representing the code with the body replaced by '...'
    """
    if isinstance(node, ast.Module):
        return "This is only possible in the distance func and this string is used to make the cost of insert and remove not zero"
    if node is None:
        return ""
    # Create a deep copy of the node to avoid modifying the original AST
    node_copy = copy.deepcopy(node)

    # Get the indent from col_offset
    if hasattr(node_copy, "col_offset"):
        indent = " " * node_copy.col_offset
    else:
        indent = ""

    # Convert the modified AST back to code
    # Replace the body of the node with '...'
    if hasattr(node_copy, "body"):
        if not body:
            node_copy.body = [ast.Expr(value=ast.Constant(value=Ellipsis))]

    code = astor.to_source(node_copy)
    code = code.strip("\n")
    if hasattr(node_copy, "body"):
        if not body:
            code = code.replace("...", "")
            code = code.strip()

    code = "\n".join([indent + line for line in code.split("\n")])

    return code


def show_ast(node: ast.AST, filename: str = "ast"):
    """
    Visualize the AST using graphviz
    """
    dot = Digraph()

    def traverse(node):
        dot.node(str(id(node)), str(node.__class__.__name__))
        for child in get_children(node):
            dot.edge(str(id(node)), str(id(child)))
            traverse(child)

    traverse(node)
    dot.render(filename, format="png", cleanup=True)


def get_actions_in_nl_py(code_a: str, code_b: str, with_vector: bool = False):
    try:
        ast_a = ast.parse(code_a)
        ast_b = ast.parse(code_b)
        if DEBUG:
            show_ast(ast_a, "ast_a")
            show_ast(ast_b, "ast_b")
    except SyntaxError as e:
        raise ValueError(e, "Invalid code")

    # traverse the ast_a and ast_b, build a mapping from level to node list and node to level, give each node a id
    node_id = 0

    def traverse(node, level, node_flatten, node_id_to_level, level_to_node_ids):
        nonlocal node_id
        node.id = node_id
        node.level = level
        node_flatten.append(node)

        if level not in level_to_node_ids:
            level_to_node_ids[level] = []
        level_to_node_ids[level].append(node_id)
        node_id_to_level[node_id] = level

        node_id += 1
        for child in get_children(node):
            traverse(
                child,
                level + 1,
                node_flatten,
                node_id_to_level,
                level_to_node_ids,
            )

    a_level_to_node_ids = {}
    a_node_id_to_level = {}
    a_node_flatten = []
    b_node_id_to_level = {}
    traverse(ast_a, 0, a_node_flatten, a_node_id_to_level, a_level_to_node_ids)
    node_id = 0
    traverse(ast_b, 0, [], b_node_id_to_level, {})
    n_level = (
        max(max(a_node_id_to_level.values()), max(b_node_id_to_level.values())) + 1
    )

    actions = _get_ast_actions(ast_a, ast_b)

    if with_vector:
        action_types = [Operation.insert, Operation.remove, Operation.update]
        code_element_types = [
            ast.Expr,
            ast.Expression,
            ast.Constant,
            ast.Call,
            ast.List,
            ast.Tuple,
            ast.Dict,
            ast.Assign,
            ast.AugAssign,
            ast.Return,
            ast.If,
            ast.For,
            ast.While,
            ast.Break,
            ast.Continue,
            ast.Try,
            ast.With,
        ]

        vector_dict = {
            action_type: {element_type: 0 for element_type in code_element_types}
            for action_type in action_types
        }

        for action in actions:
            if action.type not in action_types:
                continue
            if (type(action.arg1) not in code_element_types) and (
                type(action.arg2) not in code_element_types
            ):
                print(
                    "Code element type {} and {} not supported".format(
                        type(action.arg1), type(action.arg2)
                    )
                )
                continue
            if action.type in [Operation.insert]:
                vector_dict[action.type][type(action.arg2)] += 1
            elif action.type in [Operation.remove, Operation.move]:
                vector_dict[action.type][type(action.arg1)] += 1
            elif action.type in [Operation.update, Operation.reorder]:
                # for update, we count both arg1 and arg2
                if (type(action.arg1) not in code_element_types) or (
                    type(action.arg2) not in code_element_types
                ):
                    print(
                        "Code element type {} or {} not supported".format(
                            type(action.arg1), type(action.arg2)
                        )
                    )
                    continue
                vector_dict[action.type][type(action.arg1)] += 1
                vector_dict[action.type][type(action.arg2)] += 1

        actions_vector = []
        for action_type in action_types:
            for code_element_type in code_element_types:
                actions_vector.append(vector_dict[action_type][code_element_type])

    # check for reorder actions
    # if two actions are update actions and they update a->b and b->a, then they are reorder actions
    for i in range(0, len(actions)):
        for j in range(i + 1, len(actions)):
            if (
                actions[i].type == Operation.update
                and actions[j].type == Operation.update
            ):
                if ast_node_eq(actions[i].arg1, actions[j].arg2) and ast_node_eq(
                    actions[i].arg2, actions[j].arg1
                ):
                    actions[i].type = Operation.reorder
                    actions[j].type = Operation.empty
                    actions[i].arg2 = actions[j].arg1
                    break

    if DEBUG:
        for action in actions:
            print(action)

    # assemble the insert/remove of a subtree
    # if there are sequencial insert/remove and they are in the same level, then they are siblings.
    # if there are sequencial insert/remove and they are in the different level, then they are parent-child.
    i = 0
    while i < len(actions):
        post_order_nodes = []
        if actions[i].type == Operation.insert or actions[i].type == Operation.remove:
            post_order_nodes.append(actions[i])
            for j in range(i + 1, len(actions)):
                if actions[j].type == actions[i].type:
                    post_order_nodes.append(actions[j])
                else:
                    break
            highest_level = n_level
            this_is_insert_list = True
            if actions[i].type == Operation.remove:
                this_is_insert_list = False
            # find all the roots of subtrees in the post_order_nodes
            roots = []
            now_highest_level_in_the_remaining = [1e9] * (len(post_order_nodes) + 1)
            for r_pon_i, post_order_node in enumerate(reversed(post_order_nodes)):
                pon_i = len(post_order_nodes) - r_pon_i - 1
                if this_is_insert_list:
                    level = b_node_id_to_level[post_order_node.arg2.id]
                else:
                    level = a_node_id_to_level[post_order_node.arg1.id]
                if level <= now_highest_level_in_the_remaining[pon_i + 1]:
                    now_highest_level_in_the_remaining[pon_i] = level
                else:
                    now_highest_level_in_the_remaining[pon_i] = (
                        now_highest_level_in_the_remaining[pon_i + 1]
                    )
            for pon_i, post_order_node in enumerate(post_order_nodes):
                if this_is_insert_list:
                    level = b_node_id_to_level[post_order_node.arg2.id]
                else:
                    level = a_node_id_to_level[post_order_node.arg1.id]
                if now_highest_level_in_the_remaining[pon_i] == level:
                    roots.append(pon_i)
            if DEBUG:
                print(now_highest_level_in_the_remaining)
                print(roots)
            # build ast trees for each root
            last_root = -1
            for root in roots:
                root_node = (
                    post_order_nodes[root].arg2
                    if this_is_insert_list
                    else post_order_nodes[root].arg1
                )
                root_node.body = []
                for pon_i in range(root - 1, last_root, -1):
                    if this_is_insert_list:
                        node = post_order_nodes[pon_i].arg2
                    else:
                        node = post_order_nodes[pon_i].arg1
                    node.body = []
                    level = (
                        b_node_id_to_level[node.id]
                        if this_is_insert_list
                        else a_node_id_to_level[node.id]
                    )
                    # get the first level-1 node
                    parent = root_node
                    for _ in range(highest_level + 1, level):
                        parent = parent.body[0]
                    parent.body.insert(0, node)

                if this_is_insert_list:
                    actions[i + root].arg2 = root_node
                else:
                    actions[i + root].arg1 = root_node
                for pon_i in range(root - 1, last_root, -1):
                    actions[i + pon_i].type = Operation.empty_insert_remove

                last_root = root
            i = i + len(post_order_nodes)
        else:
            i += 1
    if DEBUG:
        for action in actions:
            print(action)

    # check for move actions
    # if two actions are remove and insert actions and they remove a and insert a, then they are move actions
    for i in range(0, len(actions)):
        for j in range(0, len(actions)):
            if (
                actions[i].type == Operation.remove
                and actions[j].type == Operation.insert
            ):
                if ast_node_eq(actions[i].arg1, actions[j].arg2):
                    actions[i].type = Operation.empty
                    actions[j].type = Operation.move
                    actions[j].arg1 = actions[i].arg1
                    break

    insert_pos_per_level = [None] * n_level

    actions_in_nl = []
    for action in actions:
        if action.type == action.insert:
            level = b_node_id_to_level[action.arg2.id]

            if insert_pos_per_level[level]:
                actions_in_nl.append(
                    f"Insert: '{recover_code_with_ellipsis(action.arg2, body=True)}' after '{recover_code_with_ellipsis(insert_pos_per_level[level], body=True)}' at line {insert_pos_per_level[level].end_lineno}"
                )
            else:
                if isinstance(
                    a_node_flatten[a_level_to_node_ids[level - 1][0]], ast.Module
                ):
                    actions_in_nl.append(
                        f"Insert: '{recover_code_with_ellipsis(action.arg2, body=True)}' at the beginning"
                    )
                else:
                    actions_in_nl.append(
                        f"Insert: '{recover_code_with_ellipsis(action.arg2, body=True)}' after '{recover_code_with_ellipsis(a_node_flatten[a_level_to_node_ids[level-1][0]])}' at line {a_node_flatten[a_level_to_node_ids[level-1][0]].lineno}"
                    )
        elif action.type == action.move:
            level = b_node_id_to_level[action.arg2.id]
            if insert_pos_per_level[level]:
                actions_in_nl.append(
                    f"Move: '{recover_code_with_ellipsis(action.arg1, body=True)}' at line {action.arg1.lineno} to after '{recover_code_with_ellipsis(insert_pos_per_level[level], body=True)}' at line {insert_pos_per_level[level].end_lineno}"
                )
            else:
                if isinstance(
                    a_node_flatten[a_level_to_node_ids[level - 1][0]], ast.Module
                ):
                    actions_in_nl.append(
                        f"Move: '{recover_code_with_ellipsis(action.arg1, body=True)}' at line {action.arg1.lineno} to the beginning"
                    )
                else:
                    actions_in_nl.append(
                        f"Move: '{recover_code_with_ellipsis(action.arg1, body=True)}' at line {action.arg1.lineno} to after '{recover_code_with_ellipsis(a_node_flatten[a_level_to_node_ids[level-1][0]])}' at line {a_node_flatten[a_level_to_node_ids[level-1][0]].lineno}"
                    )
        elif action.type == action.empty_insert_remove:
            pass
        else:
            level = a_node_id_to_level[action.arg1.id]
            insert_pos_per_level[level] = action.arg1

            if action.type == action.remove:
                actions_in_nl.append(
                    f"Remove: '{recover_code_with_ellipsis(action.arg1, body=True)}' at line {action.arg1.lineno}"
                )
            elif action.type == action.update:
                actions_in_nl.append(
                    f"Update: '{recover_code_with_ellipsis(action.arg1)}' -> '{recover_code_with_ellipsis(action.arg2)}' at line {action.arg1.lineno}"
                )
            elif action.type == action.reorder:
                actions_in_nl.append(
                    f"Reorder: exchange '{recover_code_with_ellipsis(action.arg1)}' at line {action.arg1.lineno} and '{recover_code_with_ellipsis(action.arg2)}' at line {action.arg2.lineno}"
                )

            elif action.type == action.empty:
                pass

            a_level_to_node_ids[level].pop(0)
            for i in range(level + 1, n_level):
                insert_pos_per_level[i] = None

    if with_vector:
        return actions_in_nl, actions_vector
    return actions_in_nl


def get_buggy_lines(code_a: str, code_b: str):
    # this function is used to get the buggy lines in the code a
    try:
        ast_a = ast.parse(code_a)
        ast_b = ast.parse(code_b)
        if DEBUG:
            show_ast(ast_a, "ast_a")
            show_ast(ast_b, "ast_b")
    except SyntaxError as e:
        raise ValueError(e, "Invalid code")

    # traverse the ast_a and ast_b, build a mapping from level to node list and node to level, give each node a id
    node_id = 0

    def traverse(node, level, node_flatten, node_id_to_level, level_to_node_ids):
        nonlocal node_id
        node.id = node_id
        node.level = level
        node_flatten.append(node)

        if level not in level_to_node_ids:
            level_to_node_ids[level] = []
        level_to_node_ids[level].append(node_id)
        node_id_to_level[node_id] = level

        node_id += 1
        for child in get_children(node):
            traverse(
                child,
                level + 1,
                node_flatten,
                node_id_to_level,
                level_to_node_ids,
            )

    a_level_to_node_ids = {}
    a_node_id_to_level = {}
    a_node_flatten = []
    b_node_id_to_level = {}
    traverse(ast_a, 0, a_node_flatten, a_node_id_to_level, a_level_to_node_ids)
    node_id = 0
    traverse(ast_b, 0, [], b_node_id_to_level, {})
    n_level = (
        max(max(a_node_id_to_level.values()), max(b_node_id_to_level.values())) + 1
    )

    actions = _get_ast_actions(ast_a, ast_b)
    buggy_lines = {}  # line_no: content
    for action in actions:
        if action.type == action.remove:
            buggy_lines[action.arg1.lineno] = recover_code_with_ellipsis(action.arg1)
        elif action.type == action.update:
            buggy_lines[action.arg1.lineno] = recover_code_with_ellipsis(action.arg1)
        elif action.type == action.insert:
            pass  # The insert action is not considered now
    return buggy_lines


def _get_ast_actions(ast_a: ast.AST, ast_b: ast.AST) -> List[Operation]:

    try:
        cost, actions = distance(
            ast_a,
            ast_b,
            get_children=get_children,
            insert_cost=insert_cost,
            remove_cost=remove_cost,
            update_cost=update_cost,
            return_operations=True,
        )
    except Exception as e:
        raise ValueError(e, "Error in computing AST edit actions")

    return actions


def get_ast_edit_distance(
    ast_a: ast.AST,
    ast_b: ast.AST,
    insert_cost=insert_cost,
    remove_cost=remove_cost,
    update_cost=update_cost,
) -> int:
    # traverse the ast_a and ast_b, build a mapping from level to node list and node to level, give each node a id
    node_id = 0

    def traverse(node, level, node_flatten, node_id_to_level, level_to_node_ids):
        nonlocal node_id
        node.id = node_id
        node.level = level
        node_flatten.append(node)

        if level not in level_to_node_ids:
            level_to_node_ids[level] = []
        level_to_node_ids[level].append(node_id)
        node_id_to_level[node_id] = level

        node_id += 1
        for child in get_children(node):
            traverse(
                child,
                level + 1,
                node_flatten,
                node_id_to_level,
                level_to_node_ids,
            )

    traverse(ast_a, 0, [], {}, {})
    node_id = 0
    traverse(ast_b, 0, [], {}, {})

    try:
        cost, actions = distance(
            ast_a,
            ast_b,
            get_children=get_children,
            insert_cost=insert_cost,
            remove_cost=remove_cost,
            update_cost=update_cost,
            return_operations=True,
        )
    except Exception as e:
        raise ValueError(e, "Error in computing AST edit actions")

    return cost


if __name__ == "__main__":

    DEBUG = True

    code_a = (
        """N = int(input())\nK = int(input())\n\nans = 1\ncount = 0\nwhile ans < K:\n    ans = 2 * ans\n    count += 1\nans = ans + K*(N-count)\n\nprint(ans)"""
    )

    code_b = """N = int(input())\nK = int(input())\n\nans = 1\n\nfor i in range(N):\n    if ans < K:\n        ans = 2*ans\n    else:\n        ans = ans + K\n\nprint(ans)"""

    import difflib

    # print the git diff of code a and code b
    print("\n".join(difflib.unified_diff(code_b.splitlines(), code_a.splitlines())))

    print(get_actions_in_nl_py(code_a, code_b))
