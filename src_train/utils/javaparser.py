import javalang
import javalang.ast
from javalang.tree import *
from collections import OrderedDict
import simplejson as json

from loguru import logger


def get_ast_tree(code):
    """
    Parses Java code and returns the AST as a tree structure
    Args:
        code: Java code as a string
    Returns:
        Tree structure of the AST
    """
    tree = _parse_with_positions(code)
    return tree.types[0]


def get_ast_dict(code):
    """
    Parses Java code and returns the AST as a dictionary
    Args:
        code: Java code as a string
    Returns:
        Dictionary representation of the AST
    """
    tree = _parse_with_positions(code)
    return _get_ast_dict(tree)


def print_ast_tree(code, indent=0, is_last=True, marker="├── "):
    """
    Pretty-prints the AST tree structure with visual hierarchy
    Args:
        code: Java code as a string
        indent: Current indentation level
        is_last: Whether this is the last child of its parent
        marker: Prefix marker for tree branches
    """
    ast_dict = get_ast_dict(code)
    _print_ast_tree(ast_dict, indent, is_last, marker)
    return


def _print_ast_tree(node, indent=0, is_last=True, marker="├── "):
    """
    Pretty-prints the AST tree structure with visual hierarchy
    Args:
        node: The tree node structure from get_ast_dict
        indent: Current indentation level
        is_last: Whether this is the last child of its parent
        marker: Prefix marker for tree branches
    """
    if isinstance(node, (str, int, float, bool)):
        print(" " * indent + marker + str(node))
        return

    # Handle dictionaries (nodes)
    if isinstance(node, dict):
        for i, (key, value) in enumerate(node.items()):
            is_last_item = i == len(node) - 1
            new_marker = "└── " if is_last_item else "├── "

            # Print current node
            print(" " * indent + marker + key)

            # Recursively print children
            if isinstance(value, (dict, list)):
                _print_ast_tree(value, indent + 4, is_last_item, new_marker)
            else:
                print(" " * (indent + 4) + new_marker + str(value))

    # Handle lists (multiple children)
    elif isinstance(node, list):
        for i, item in enumerate(node):
            is_last_item = i == len(node) - 1
            new_marker = "└── " if is_last_item else "├── "
            _print_ast_tree(item, indent, is_last_item, new_marker)


def traverse_ast(node, process_func):
    """
    Traverses the AST and applies a processing function to each node
    Args:
        node: The AST node to start traversal from
        process_func: Function to process each node
    """
    # Process the current node
    process_func(node)

    # Recursively traverse child nodes
    for attr in node.attrs:
        value = getattr(node, attr)
        if isinstance(value, javalang.ast.Node):
            traverse_ast(value, process_func)
        elif isinstance(value, list):
            for item in value:
                if isinstance(item, javalang.ast.Node):
                    traverse_ast(item, process_func)


def get_node_code(node, with_body=False):
    """
    Get the exact code content for a specific AST node
    Args:
        node: The AST node
    """

    code = ""

    # with body is not supported yet
    if hasattr(node, "name"):
        code = node.name
    elif hasattr(node, "operator"):
        code = node.operator
    elif isinstance(node, ReturnStatement):
        code = "return"
    elif isinstance(node, IfStatement):
        code = "if"
    # elif isinstance(node, BlockStatement) or isinstance(node, StatementExpression) or isinstance(node, Statement):
    #     code = "empty statement"
    elif isinstance(node, Assignment):
        code = "="
    elif isinstance(node, Literal):
        code = node.value
    elif isinstance(node, MethodInvocation) or isinstance(node, MemberReference):
        code = node.member
    elif isinstance(node, ClassCreator):
        code = "new"
    elif isinstance(node, ClassReference):
        code = "class reference"
    # elif isinstance(node, LocalVariableDeclaration):
    #     code = "empty"
    # elif isinstance(node, VariableDeclaration):
    #     code = "empty"
    elif isinstance(node, SuperMethodInvocation):
        code = node.member
    elif isinstance(node, ArrayCreator):
        code = "new"
    elif isinstance(node, ArrayInitializer):
        code = "[]"
    elif isinstance(node, SuperConstructorInvocation):
        code = "super"
    elif isinstance(node, This):
        code = "this"
    elif isinstance(node, ExplicitConstructorInvocation):
        code = "this"
    elif isinstance(node, ForControl):
        code = "for"
    elif isinstance(node, ForStatement):
        code = "for"
    elif isinstance(node, WhileStatement):
        code = "while"
    elif isinstance(node, DoStatement):
        code = "do"
    elif isinstance(node, TryStatement):
        code = "try"
    elif isinstance(node, CatchClause):
        code = "catch"
    elif isinstance(node, ArraySelector):
        code = "[]"
    elif isinstance(node, Cast):
        code = "cast"
    elif isinstance(node, ThrowStatement):
        code = "throw"
    elif isinstance(node, BreakStatement):
        code = "break"
    elif isinstance(node, ContinueStatement):
        code = "continue"
    elif isinstance(node, SynchronizedStatement):
        code = "synchronized"
    elif isinstance(node, AssertStatement):
        code = "assert"
    elif isinstance(node, SwitchStatement):
        code = "switch"
    elif isinstance(node, SwitchStatementCase):
        code = "case"
    elif isinstance(node, TernaryExpression):
        code = "?:"
    elif isinstance(node, TypeArgument):
        code = "type argument"
    elif isinstance(node, EnhancedForControl):
        code = "for"
    else:
        logger.error("Unknown node type: {}".format(type(node)))
        logger.error("Node: {}".format(node))
        raise ValueError("Unknown node type: {}".format(type(node)))

    if with_body:
        # If the node has a body, return the body code
        if hasattr(node, "body"):
            for child_node in node.body:
                code += get_node_code(child_node, with_body=True)

    return code


def _parse_with_positions(code):
    tokens = javalang.tokenizer.tokenize(code)
    # tokens = list(tokens)
    # Create a parser with the tokens
    # and parse the code
    parser = javalang.parser.Parser(tokens)
    return parser.parse()


def _get_ast_dict(node: CompilationUnit, depth=0):
    """
    Recursively traverses javalang AST and returns a tree structure
    Args:
        node: The AST node to start traversal from
        depth: Current depth in the tree (used for indentation)
    Returns:
        OrderedDict representing the tree structure
    """
    tree = OrderedDict()

    # Add node type as the root of this subtree
    node_type = node.__class__.__name__
    tree[node_type] = OrderedDict()

    if hasattr(node, "_position"):
        # Some nodes store position as _position
        pos = getattr(node, "_position", None)
        if pos:
            tree[node_type]["position"] = {
                "line": pos.line,
                "column": pos.column,
            }

    # Handle each attribute of the node
    for attr in node.attrs:
        value = getattr(node, attr)

        if value is None:
            continue

        # Handle child nodes
        if isinstance(value, javalang.ast.Node):
            tree[node_type][attr] = _get_ast_dict(value, depth + 1)

        # Handle lists of nodes
        elif (
            isinstance(value, list)
            and value
            and isinstance(value[0], javalang.ast.Node)
        ):
            tree[node_type][attr] = [_get_ast_dict(child, depth + 1) for child in value]

        # Handle primitive values
        else:
            tree[node_type][attr] = str(value)

    return tree


if "__main__" == __name__:
    # Example Java code
    java_code = """public class Example {
        public String caverphone(String txt) {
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
    }
}
    """

    # Parse the Java code
    tree = get_ast_tree(java_code)

    traverse_ast(
        tree,
        lambda node: print(
            f"Type: {type(node)}, Pos: {getattr(node, '_position', None)}"
        ),
    )

    # print_ast_tree(java_code)
