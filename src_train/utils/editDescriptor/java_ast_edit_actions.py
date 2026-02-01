import sys
import os
import Levenshtein

from typing import List
from graphviz import Digraph
from javalang.ast import Node
from loguru import logger
from javalang.tree import *


pwd = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(pwd, ".."))

from editDescriptor.tree_edit_distance import distance, Operation
from javaparser import get_ast_tree, get_node_code

DEBUG = False


def get_children(node: Node):
    # traverse all the attributes of the node and get the children
    children = []
    for attr in node.attrs:
        value = getattr(node, attr)
        if value is None:
            continue

        # Handle child nodes
        if isinstance(value, Node):
            safe_extend(children, [value])
        # Handle lists of nodes
        elif isinstance(value, list) and value and isinstance(value[0], Node):
            safe_extend(children, value)
    return children


def safe_extend(lst, items):
    for item in items:
        if not isinstance(item, Node):
            logger.error(f"Item is not a Node: {item}, type: {type(item)}")
            raise ValueError(f"Item is not a Node: {item}, type: {type(item)}")
        if isinstance(item, LocalVariableDeclaration) or isinstance(
            item, VariableDeclaration
        ):
            safe_extend(lst, item.declarators)
            safe_extend(lst, [item.type])
        elif isinstance(item, BlockStatement):
            safe_extend(lst, item.statements)
        elif isinstance(item, StatementExpression):
            safe_extend(lst, [item.expression])
        # elif isinstance(item, Statement):
        #     pass # skip statement
        else:
            lst.append(item)


def ast_node_eq(node1, node2) -> bool:
    """
    Check if two AST nodes are equal
    """

    return get_node_code(node1) == get_node_code(node2)


def update_cost(a, b) -> int:
    """
    Cost function for updating two AST nodes
    """
    # the update between two nodes with different levels is not allowed
    # NOTE: this may cause the distance not the best actually but it can prevent bugs in the level analysis
    if a.level != b.level:
        return int(1e9)
    # Define groups of similar node types that humans might reasonably convert between
    # similar_type_groups = [
    #     # Loop constructs
    #     {ForStatement, WhileStatement},
    #     # Comparison operators
    #     {
    #         ast.Eq,
    #         ast.NotEq,
    #         ast.Lt,
    #         ast.LtE,
    #         ast.Gt,
    #         ast.GtE,
    #         ast.Is,
    #         ast.IsNot,
    #         ast.In,
    #         ast.NotIn,
    #     },
    #     # Boolean operators
    #     {ast.And, ast.Or},
    #     # Arithmetic operators
    #     {ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow},
    #     # Unary operators
    #     {ast.UAdd, ast.USub, ast.Not, ast.Invert},
    #     # Function-related nodes
    #     {ast.FunctionDef, ast.AsyncFunctionDef},
    #     # Context managers
    #     {ast.With, ast.AsyncWith},
    #     # Comprehensions
    #     {ast.ListComp, ast.SetComp, ast.GeneratorExp, ast.DictComp},
    # ]
    # the update between two nodes with different types is not allowed
    if a.__class__ == b.__class__:
        pass
    else:
        # for group in similar_type_groups:
        #     if a.__class__ in group and b.__class__ in group:
        #         break
        # else:
        logger.debug(f"The update from {a.__class__} to {b.__class__} is not allowed")
        return int(1e9)
    return Levenshtein.distance(get_node_code(a), get_node_code(b))


def insert_cost(node) -> int:
    """
    Cost function for inserting an AST node
    """
    try:
        return len(get_node_code(node))
    except Exception as e:
        logger.error(f"Error in inserting AST node: {e}")
        logger.error(f"Node: {node}")
        raise ValueError(e, "Error in inserting AST node")


def remove_cost(node) -> int:
    """
    Cost function for removing an AST node
    """
    return len(get_node_code(node))


def show_ast(node, filename: str = "ast"):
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


def get_actions_in_nl_java(code_a: str, code_b: str, with_vector: bool = False):
    code_a = f"class Dummy {{\n{code_a}\n}}"
    code_b = f"class Dummy {{\n{code_b}\n}}"
    try:
        ast_a = get_ast_tree(code_a)
        ast_b = get_ast_tree(code_b)
        if DEBUG:
            show_ast(ast_a, "ast_a")
            show_ast(ast_b, "ast_b")
    except SyntaxError as e:
        raise ValueError(e, "Invalid code")

    # traverse the ast_a and ast_b, build a mapping from level to node list and node to level, give each node a id
    node_id = 0

    def traverse(node, level, node_flatten, node_id_to_level, level_to_node_ids):
        nonlocal node_id
        try:
            node.id = node_id
        except Exception as e:
            print(node)
            exit(1)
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
                    "Insert: '{}' after '{}' at {}".format(
                        get_node_code(action.arg2, with_body=True),
                        get_node_code(insert_pos_per_level[level], with_body=True),
                        getattr(insert_pos_per_level[level], "_position", None),
                    )
                )
            else:
                if isinstance(
                    a_node_flatten[a_level_to_node_ids[level - 1][0]], ClassDeclaration
                ):
                    actions_in_nl.append(
                        f"Insert: '{get_node_code(action.arg2, with_body=True)}' at the beginning"
                    )
                else:
                    actions_in_nl.append(
                        "Insert: '{}' after '{}' at {}".format(
                            get_node_code(action.arg2, with_body=True),
                            get_node_code(
                                a_node_flatten[a_level_to_node_ids[level - 1][0]]
                            ),
                            getattr(
                                a_node_flatten[a_level_to_node_ids[level - 1][0]],
                                "_position",
                                None,
                            ),
                        )
                    )
        elif action.type == action.move:
            level = b_node_id_to_level[action.arg2.id]
            if insert_pos_per_level[level]:
                actions_in_nl.append(
                    "Move: '{}' at {} to after '{}' at {}".format(
                        get_node_code(action.arg1, with_body=True),
                        getattr(action.arg1, "_position", None),
                        get_node_code(insert_pos_per_level[level], with_body=True),
                        getattr(insert_pos_per_level[level], "_position", None),
                    )
                )
            else:
                if isinstance(
                    a_node_flatten[a_level_to_node_ids[level - 1][0]], ClassDeclaration
                ):
                    actions_in_nl.append(
                        "Move: '{}' at {} to the beginning".format(
                            get_node_code(action.arg1, with_body=True),
                            getattr(action.arg1, "_position", None),
                        )
                    )
                else:
                    actions_in_nl.append(
                        "Move: '{}' at {} to after '{}' at {}".format(
                            get_node_code(action.arg1, with_body=True),
                            getattr(action.arg1, "_position", None),
                            get_node_code(
                                a_node_flatten[a_level_to_node_ids[level - 1][0]]
                            ),
                            getattr(
                                a_node_flatten[a_level_to_node_ids[level - 1][0]],
                                "_position",
                                None,
                            ),
                        )
                    )
        elif action.type == action.empty_insert_remove:
            pass
        else:
            level = a_node_id_to_level[action.arg1.id]
            insert_pos_per_level[level] = action.arg1

            if action.type == action.remove:
                actions_in_nl.append(
                    "Remove: '{}' at {}".format(
                        get_node_code(action.arg1, with_body=True),
                        getattr(action.arg1, "_position", None),
                    )
                )
            elif action.type == action.update:
                actions_in_nl.append(
                    "Update: '{}' -> '{}' at {}".format(
                        get_node_code(action.arg1),
                        get_node_code(action.arg2),
                        getattr(action.arg1, "_position", None),
                    )
                )
            elif action.type == action.reorder:
                actions_in_nl.append(
                    f"Reorder: exchange '{get_node_code(action.arg1)}' at {getattr(action.arg1, '_position', None)} and '{get_node_code(action.arg2)}' at {getattr(action.arg2, '_position', None)}"
                )

            elif action.type == action.empty:
                pass

            a_level_to_node_ids[level].pop(0)
            for i in range(level + 1, n_level):
                insert_pos_per_level[i] = None

    # if with_vector:
    #     return actions_in_nl, actions_vector
    return actions_in_nl


def _get_ast_actions(ast_a, ast_b) -> List[Operation]:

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


def get_ast_edit_distance(code_a: str, code_b: str, with_vector: bool = False):
    code_a = f"class Dummy {{\n{code_a}\n}}"
    code_b = f"class Dummy {{\n{code_b}\n}}"
    try:
        ast_a = get_ast_tree(code_a)
        ast_b = get_ast_tree(code_b)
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

    DEBUG = False

    code_b = """    public String caverphone(String txt) {
        // NOTE: Version 1.0 of Caverphone is easily derivable from this code 
        // by commenting out the 2.0 lines and adding in the 1.0 lines

        if( txt == null || txt.length() == 0 ) {
            return \"1111111111\";
        }

        // 1. Convert to lowercase
        txt = txt.toLowerCase(java.util.Locale.ENGLISH);

        // 2. Remove anything not A-Z
        txt = txt.replaceAll(\"[^a-z]\", \"\");

        // 2.5. Remove final e
        txt = txt.replaceAll(\"e$\", \"\");             // 2.0 only

        // 3. Handle various start options
        txt = txt.replaceAll(\"^cough\", \"cou2f\");
        txt = txt.replaceAll(\"^rough\", \"rou2f\");
        txt = txt.replaceAll(\"^tough\", \"tou2f\");
        txt = txt.replaceAll(\"^enough\", \"enou2f\");  // 2.0 only
        txt = txt.replaceAll(\"^trough\", \"trou2f\");  // 2.0 only - note the spec says ^enough here again, c+p error I assume
        txt = txt.replaceAll(\"^gn\", \"2n\");

        // End 
        txt = txt.replaceAll(\"^mb\", \"m2\");

        // 4. Handle replacements
        txt = txt.replaceAll(\"cq\", \"2q\");
        txt = txt.replaceAll(\"ci\", \"si\");
        txt = txt.replaceAll(\"ce\", \"se\");
        txt = txt.replaceAll(\"cy\", \"sy\");
        txt = txt.replaceAll(\"tch\", \"2ch\");
        txt = txt.replaceAll(\"c\", \"k\");
        txt = txt.replaceAll(\"q\", \"k\");
        txt = txt.replaceAll(\"x\", \"k\");
        txt = txt.replaceAll(\"v\", \"f\");
        txt = txt.replaceAll(\"dg\", \"2g\");
        txt = txt.replaceAll(\"tio\", \"sio\");
        txt = txt.replaceAll(\"tia\", \"sia\");
        txt = txt.replaceAll(\"d\", \"t\");
        txt = txt.replaceAll(\"ph\", \"fh\");
        txt = txt.replaceAll(\"b\", \"p\");
        txt = txt.replaceAll(\"sh\", \"s2\");
        txt = txt.replaceAll(\"z\", \"s\");
        txt = txt.replaceAll(\"^[aeiou]\", \"A\");
        txt = txt.replaceAll(\"[aeiou]\", \"3\");
        txt = txt.replaceAll(\"j\", \"y\");        // 2.0 only
        txt = txt.replaceAll(\"^y3\", \"Y3\");     // 2.0 only
        txt = txt.replaceAll(\"^y\", \"A\");       // 2.0 only
        txt = txt.replaceAll(\"y\", \"3\");        // 2.0 only
        txt = txt.replaceAll(\"3gh3\", \"3kh3\");
        txt = txt.replaceAll(\"gh\", \"22\");
        txt = txt.replaceAll(\"g\", \"k\");
        txt = txt.replaceAll(\"s+\", \"S\");
        txt = txt.replaceAll(\"t+\", \"T\");
        txt = txt.replaceAll(\"p+\", \"P\");
        txt = txt.replaceAll(\"k+\", \"K\");
        txt = txt.replaceAll(\"f+\", \"F\");
        txt = txt.replaceAll(\"m+\", \"M\");
        txt = txt.replaceAll(\"n+\", \"N\");
        txt = txt.replaceAll(\"w3\", \"W3\");
        //txt = txt.replaceAll(\"wy\", \"Wy\");    // 1.0 only
        txt = txt.replaceAll(\"wh3\", \"Wh3\");
        txt = txt.replaceAll(\"w$\", \"3\");       // 2.0 only
        //txt = txt.replaceAll(\"why\", \"Why\");  // 1.0 only
        txt = txt.replaceAll(\"w\", \"2\");
        txt = txt.replaceAll(\"^h\", \"A\");
        txt = txt.replaceAll(\"h\", \"2\");
        txt = txt.replaceAll(\"r3\", \"R3\");
        txt = txt.replaceAll(\"r$\", \"3\");       // 2.0 only
        //txt = txt.replaceAll(\"ry\", \"Ry\");    // 1.0 only
        txt = txt.replaceAll(\"r\", \"2\");
        txt = txt.replaceAll(\"l3\", \"L3\");
        txt = txt.replaceAll(\"l$\", \"3\");       // 2.0 only
        //txt = txt.replaceAll(\"ly\", \"Ly\");    // 1.0 only
        txt = txt.replaceAll(\"l\", \"2\");
        //txt = txt.replaceAll(\"j\", \"y\");      // 1.0 only
        //txt = txt.replaceAll(\"y3\", \"Y3\");    // 1.0 only
        //txt = txt.replaceAll(\"y\", \"2\");      // 1.0 only

        // 5. Handle removals
        txt = txt.replaceAll(\"2\", \"\");
        txt = txt.replaceAll(\"3$\", \"A\");       // 2.0 only
        txt = txt.replaceAll(\"3\", \"\");

        // 6. put ten 1s on the end
        txt = txt + \"111111\" + \"1111\";        // 1.0 only has 6 1s

        // 7. take the first six characters as the code
        return txt.substring(0, 10);          // 1.0 truncates to 6
    }"""

    code_a = """    public String caverphone(String txt) {
        // NOTE: Version 1.0 of Caverphone is easily derivable from this code 
        // by commenting out the 2.0 lines and adding in the 1.0 lines

        if( txt == null || txt.length() == 0 ) {
            return \"1111111111\";
        }

        // 1. Convert to lowercase
        txt = txt.toLowerCase(java.util.Locale.ENGLISH);

        // 2. Remove anything not A-Z
        txt = txt.replaceAll(\"[^a-z]\", \"\");

        // 2.5. Remove final e
        txt = txt.replaceAll(\"e$\", \"\");             // 2.0 only

        // 3. Handle various start options
        txt = txt.replaceAll(\"^cough\", \"cou2f\");
        txt = txt.replaceAll(\"^rough\", \"rou2f\");
        txt = txt.replaceAll(\"^tough\", \"tou2f\");
        txt = txt.replaceAll(\"^enough\", \"enou2f\");  // 2.0 only
        txt = txt.replaceAll(\"^trough\", \"trou2f\");  // 2.0 only - note the spec says ^enough here again, c+p error I assume
        txt = txt.replaceAll(\"^gn\", \"2n\");

        // End 
        txt = txt.replaceAll(\"mb$\", \"m2\");

        // 4. Handle replacements
        txt = txt.replaceAll(\"cq\", \"2q\");
        txt = txt.replaceAll(\"ci\", \"si\");
        txt = txt.replaceAll(\"ce\", \"se\");
        txt = txt.replaceAll(\"cy\", \"sy\");
        txt = txt.replaceAll(\"tch\", \"2ch\");
        txt = txt.replaceAll(\"c\", \"k\");
        txt = txt.replaceAll(\"q\", \"k\");
        txt = txt.replaceAll(\"x\", \"k\");
        txt = txt.replaceAll(\"v\", \"f\");
        txt = txt.replaceAll(\"dg\", \"2g\");
        txt = txt.replaceAll(\"tio\", \"sio\");
        txt = txt.replaceAll(\"tia\", \"sia\");
        txt = txt.replaceAll(\"d\", \"t\");
        txt = txt.replaceAll(\"ph\", \"fh\");
        txt = txt.replaceAll(\"b\", \"p\");
        txt = txt.replaceAll(\"sh\", \"s2\");
        txt = txt.replaceAll(\"z\", \"s\");
        txt = txt.replaceAll(\"^[aeiou]\", \"A\");
        txt = txt.replaceAll(\"[aeiou]\", \"3\");
        txt = txt.replaceAll(\"j\", \"y\");        // 2.0 only
        txt = txt.replaceAll(\"^y3\", \"Y3\");     // 2.0 only
        txt = txt.replaceAll(\"^y\", \"A\");       // 2.0 only
        txt = txt.replaceAll(\"y\", \"3\");        // 2.0 only
        txt = txt.replaceAll(\"3gh3\", \"3kh3\");
        txt = txt.replaceAll(\"gh\", \"22\");
        txt = txt.replaceAll(\"g\", \"k\");
        txt = txt.replaceAll(\"s+\", \"S\");
        txt = txt.replaceAll(\"t+\", \"T\");
        txt = txt.replaceAll(\"p+\", \"P\");
        txt = txt.replaceAll(\"k+\", \"K\");
        txt = txt.replaceAll(\"f+\", \"F\");
        txt = txt.replaceAll(\"m+\", \"M\");
        txt = txt.replaceAll(\"n+\", \"N\");
        txt = txt.replaceAll(\"w3\", \"W3\");
        //txt = txt.replaceAll(\"wy\", \"Wy\");    // 1.0 only
        txt = txt.replaceAll(\"wh3\", \"Wh3\");
        txt = txt.replaceAll(\"w$\", \"3\");       // 2.0 only
        //txt = txt.replaceAll(\"why\", \"Why\");  // 1.0 only
        txt = txt.replaceAll(\"w\", \"2\");
        txt = txt.replaceAll(\"^h\", \"A\");
        txt = txt.replaceAll(\"h\", \"2\");
        txt = txt.replaceAll(\"r3\", \"R3\");
        txt = txt.replaceAll(\"r$\", \"3\");       // 2.0 only
        //txt = txt.replaceAll(\"ry\", \"Ry\");    // 1.0 only
        txt = txt.replaceAll(\"r\", \"2\");
        txt = txt.replaceAll(\"l3\", \"L3\");
        txt = txt.replaceAll(\"l$\", \"3\");       // 2.0 only
        //txt = txt.replaceAll(\"ly\", \"Ly\");    // 1.0 only
        txt = txt.replaceAll(\"l\", \"2\");
        //txt = txt.replaceAll(\"j\", \"y\");      // 1.0 only
        //txt = txt.replaceAll(\"y3\", \"Y3\");    // 1.0 only
        //txt = txt.replaceAll(\"y\", \"2\");      // 1.0 only

        // 5. Handle removals
        txt = txt.replaceAll(\"2\", \"\");
        txt = txt.replaceAll(\"3$\", \"A\");       // 2.0 only
        txt = txt.replaceAll(\"3\", \"\");

        // 6. put ten 1s on the end
        txt = txt + \"111111\" + \"1111\";        // 1.0 only has 6 1s

        // 7. take the first six characters as the code
        return txt.substring(0, 10);          // 1.0 truncates to 6
    }"""
    logger.remove()
    logger.add(sys.stderr, level="ERROR")
    print(get_actions_in_nl(code_a, code_b))
