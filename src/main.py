"""Транслятор учебного конфигурационного языка в XML."""

import dicttoxml
import xml.dom.minidom
import re
import argparse
import sys
const = {}
stack = [{}]
OUT_PATH = ""
IN_PATH = ""
d_p = r"[+-]?([1-9][0-9]*|0)"
c_p = r"[_A-Za-z]+"
cd_p = r"(?:" + d_p + "|" + c_p + ")"
pat_r = rf"(?:\?\[(min|\+|\-|\*)\s{cd_p}\s{cd_p}\]|{cd_p}|"+r"\{)"


def build_argparser() -> argparse.ArgumentParser:
    """Создаёт парсер аргументов командной строки.
    Returns:
        argparse.ArgumentParser: Настроенный парсер с опциями -i, -o и -d.
    """
    p = argparse.ArgumentParser(
        prog="translator",
        description="Учебный конфигурационный язык → XML",
    )
    p.add_argument(
        "-i", "--input",
        default="-",
        help="путь к входному файлу (по умолчанию stdin: '-')",
    )
    p.add_argument(
        "-o", "--output",
        default="-",
        help="путь к выходному XML (по умолчанию stdout: '-')",
    )
    p.add_argument(
        "-d", "--max-depth",
        type=int,
        default=0,
        help="максимальная глубина вложенности словарей (0 = без ограничения)",
    )
    return p


def to_xml(path_out: str) -> None:
    """Записывает результат трансляции в XML-файл.
    Args:
        path_out: Путь-префикс, к которому дописывается «output.xml».
    """
    xml_b = dicttoxml.dicttoxml(stack[0], custom_root='data', attr_type=False)
    dom = xml.dom.minidom.parseString(xml_b)
    pretty_xml = dom.toprettyxml(indent="  ")
    with open(path_out+'output.xml', 'w', encoding='utf-8') as f:
        f.write(pretty_xml)


def get_val(arg: str, ind: int = -1) -> int:
    """Возвращает число или значение константы из токена.
    Args:
        arg: Строка с токеном выражения, например «?[+ 5 3]».
        ind: Индекс операнда в токене, разбитом по пробелам
            (-1 — последний элемент).
    Returns:
        Optional[int]: Числовое значение операнда (число или значение
        константы) либо None, если токен не является ни числом, ни именем.
    Raises:
        SyntaxError: Если имя не объявлено как константа.
    """
    arg = arg.split()[ind+1]
    if re.match(d_p, arg):
        return int(re.match(d_p, arg).group(0))
    elif re.match(c_p, arg):
        if not re.match(c_p, arg).group(0) in const:
            e_name = re.match(c_p, arg).group(0)
            raise SyntaxError(f"No such const as {e_name}")
        return const[re.match(c_p, arg).group(0)]


def parse_const(str: str) -> None:
    """Разбирает объявление константы: var name = value.
    Args:
        str: Строка с объявлением константы.
    Raises:
        SyntaxError: Если синтаксис объявления некорректен.
    """
    if str == "":
        return
    if not re.match(r"var\s[_A-Za-z]+\s=\s"+pat_r, str):
        raise SyntaxError("Invalid constant syntaxis")
    name = str.split()[1]
    str = str.split()
    for _ in range(3):
        str.pop(0)
    str = " ".join(str)
    match = re.match(r"\?\[(min|\+|\-|\*)\s"+cd_p+r"\s"+cd_p+r"\]", str)
    if match:
        arg1 = get_val(match.group(0), 0)
        arg2 = get_val(match.group(0), 1)
        if re.match(r"\?\[min", str):
            const[name] = min(arg1, arg2)
        elif re.match(r"\?\[\+", str):
            const[name] = arg1 + arg2
        elif re.match(r"\?\[\*", str):
            const[name] = arg1 * arg2
        elif re.match(r"\?\[\-", str):
            const[name] = arg1 - arg2
    match = re.match(d_p, str)
    if match:
        const[name] = int(match.group(0))


def parse_value(split_str: list, stack_item: dict) -> None:
    """Разбирает пару «имя -> значение» и кладёт её в словарь.
    Args:
        split_str: Разбитая по пробелам строка вида ["name", "->", ...].
        stack_item: Словарь, в который записывается результат.
    """
    name = split_str.pop(0)
    split_str.pop(0)
    split_str = " ".join(split_str)
    match = re.match(r"\?\[(min|\+|\-|\*)\s"+cd_p+r"\s"+cd_p+r"\]", split_str)
    if match:
        arg1 = get_val(match.group(0), 0)
        arg2 = get_val(match.group(0), 1)
        if re.match(r"\?\[min", split_str):
            stack_item[name] = min(arg1, arg2)
        elif re.match(r"\?\[\+", split_str):
            stack_item[name] = arg1 + arg2
        elif re.match(r"\?\[\*", split_str):
            stack_item[name] = arg1 * arg2
        elif re.match(r"\?\[\-", split_str):
            stack_item[name] = arg1 - arg2
    match = re.match(cd_p, split_str)
    if match:
        arg = get_val(match.group(0))
        stack_item[name] = arg


def parse_string(str: str) -> None:
    """Разбирает одну строку конфигурационного файла.
    Args:
        str: Строка конфигурации.
    Raises:
        SyntaxError: Если строка не соответствует грамматике.
    """
    split_str = str.split()
    end = split_str[0] == "}."
    if not re.match(rf"[_A-Za-z]+\s->\s{pat_r}", str) and not end:
        raise SyntaxError("Invalid string")
    if split_str[0] == "}.":
        if len(stack) == 0:
            raise SyntaxError("Too many }")
        stack.pop()
    elif split_str[2] == "{":
        if MAX_DEPTH and len(stack) + 1 > MAX_DEPTH:
            raise SyntaxError("Depth exceeded")
        stack.append({})
        stack[-2][split_str[0]] = stack[-1]
    elif re.match(r"[_A-Za-z]+\s->\s"+pat_r, str):
        parse_value(split_str, stack[-1])


def cycle_const(args: argparse.Namespace, flag: bool, f: object) -> bool:
    """Читает объявления констант до открывающей фигурной скобки.
    Args:
        args: Аргументы командной строки.
        flag: Флаг направления чтения; инвертируется при встрече «{».
        f: Открытый файл с конфигурацией.
    Returns:
        bool: Инвертированное значение flag.
    """
    while True:
        str = f.readline().strip()
        if str == "{":
            flag = -flag
            break
        parse_const(str)
    return flag


def cycle_vals(args: argparse.Namespace, flag: bool, f: object) -> bool:
    """Читает тело конфигурации до закрывающей фигурной скобки.
    Args:
        args: Аргументы командной строки.
        flag: Флаг направления чтения; инвертируется при встрече «}».
        f: Открытый файл с конфигурацией.
    Returns:
        bool: Инвертированное значение flag.
    """
    while True:
        str = f.readline().strip()
        if str == "}":
            flag = -flag
            break
        if str == "":
            continue
        print(str)
        parse_string(str)
    return flag


def main() -> None:
    """Точка входа: читает конфигурацию и сохраняет XML.
    Разбирает аргументы командной строки, читает входной файл, разбирает
    объявления констант и тело конфигурации, после чего записывает
    результат в XML.
    Raises:
        SystemExit: При синтаксической ошибке или отсутствии входного файла
            (код возврата 1).
    """
    try:
        args = build_argparser().parse_args()
        global MAX_DEPTH
        MAX_DEPTH = args.max_depth
        f = open(args.input, 'r', encoding='utf-8')
        flag = True
        flag = cycle_const(args, flag, f)
        flag = cycle_vals(args, flag, f)
        f.close()
        if len(stack) > 1:
            raise SyntaxError("Too many {")
        to_xml(args.output)
    except SyntaxError as e:
        print(f"Programmer is invalid: {e}")
        sys.exit(1)
    except FileNotFoundError:
        print(f"File not found")
        sys.exit(1)


if __name__ == "__main__":
    main()
