##############################################################################
# Лабораторная работа 4 по дисциплине ЛОИС
# Выполнена студентами группы <номер группы> БГУИР: <ФИО>, <ФИО>, <ФИО>
# Назначение файла: консольная программа обратного нечёткого логического
#   вывода (вариант 3: композиция max(max(0, x_i + y_i - 1) | i)). По
#   правилу (нечёткое бинарное отношение) и следствию (унарный нечёткий
#   предикат) программа находит все наборы значений предиката посылки и
#   выводит их в минимальной записи. База знаний читается из файла, имя
#   которого вводится с клавиатуры. Условие можно также ввести вручную
#   (с проверкой каждой строки) или выбрать из готовых баз знаний.
# Версия 1.1 (08.12.2026): добавлены меню, ручной ввод и справка.
#   Ранее: 1.0 - чтение из файла, поиск решений.
#
# Авторство:
#   Заимствовано (источник указан в комментарии к элементу): формула
#   композиции, формат базы знаний, идея наибольшего решения уравнения,
#   библиотеки Python.
#   Собственная разработка: чтение и проверка файла, ручной ввод, поиск
#   всех решений через минимальные покрытия, минимизация записи ответа,
#   консольный диалог. Элементы без указания источника - собственные.
#
# Использованные материалы:
#   [1] Голенков В.В., Ивашенко В.П., Колб Д.Г., Уваров К.А. Логические
#       основы интеллектуальных систем. Практикум. - Минск: БГУИР, 2011.
#       (формат базы знаний, постановка задачи)
#   [2] Блюмин С.Л., Шуйкова И.А., Сараев П.В., Черпаков И.В. Нечеткая
#       логика: алгебраические основы и приложения. - Липецк: ЛЭГИ, 2002.
#       (нечёткие отношения, композиция)
#   [3] Sanchez E. Resolution of composite fuzzy relation equations //
#       Information and Control. - 1976. - Vol. 30, No. 1. - P. 38-48.
#       (наибольшее решение уравнения композиции)
#   [4] Di Nola A., Sessa S., Pedrycz W., Sanchez E. Fuzzy Relation
#       Equations and Their Applications to Knowledge Engineering. -
#       Dordrecht: Kluwer, 1989. (множество решений как объединение
#       "ящиков" между минимальными и наибольшим решением)
#   [5] Wikipedia. T-norm. https://en.wikipedia.org/wiki/T-norm
#       (t-норма Лукасевича: max(0, a + b - 1))
#   [6] Python 3, модуль fractions:
#       https://docs.python.org/3/library/fractions.html
#   [7] Python 3, модуль re: https://docs.python.org/3/library/re.html
#   [8] Python 3, модуль itertools:
#       https://docs.python.org/3/library/itertools.html
#   [9] Python 3, модуль decimal:
#       https://docs.python.org/3/library/decimal.html
#   [10] Python 3, модуль os.path:
#       https://docs.python.org/3/library/os.path.html
##############################################################################

import os        # проверка, чтение файла и поиск папки с примерами [10]
import re        # регулярные выражения: проверка имён и чисел [7]
import sys       # sys.exit(): код завершения программы
from decimal import Decimal              # печать дроби десятичным числом [9]
from fractions import Fraction           # точные дроби без ошибок float [6]
from itertools import combinations       # перебор подмножеств [8]

# --- Глобальные переменные -------------------------------------------------
# Степени принадлежности хранятся как Fraction: сравнения вида
# "a + b - 1 == c" в float были бы ненадёжны (0.7 + 0.3 - 1 != 0).
ZERO = Fraction(0)
ONE = Fraction(1)

# Наибольший размер файла (байт) и наибольшее число элементов первого
# домена. Ограничение на элементы нужно потому, что поиск минимальных
# покрытий перебирает подмножества (2^n вариантов).
MAX_KB_BYTES = 1_000_000
MAX_ELEMENTS = 16

# Папка с готовыми базами знаний. Путь строится от места программы, поэтому
# работает при запуске из любой текущей папки [10].
KB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                      "knowledge_base")

# Имя и степень принадлежности по грамматике из задания [1]:
# имя - латинская буква, затем буквы и цифры; степень - 0, 0.xxx, 1, 1.00.
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9]*$")
DEGREE_RE = re.compile(r"^(1(\.0+)?|0(\.[0-9]+)?)$")


class InputError(Exception):
    """Ошибка во входных данных (текст понятен пользователю).

    pos - номер символа в строке, где найдена ошибка: по нему программа
    ставит стрелку ^ под неверным местом. Если место указать нельзя,
    pos равен None.
    """

    def __init__(self, message, pos=None):
        super().__init__(message)
        self.pos = pos


# ===========================================================================
# 1. Чтение и проверка базы знаний
# ===========================================================================
# Авторство: собственная.
def parse_degree(text):
    """Переводит строку в степень принадлежности (Fraction из [0, 1]).

    Допустимы записи 0, 0.5, 1, 1.0; всё остальное (0,5, .5, 1.5, 1/2)
    запрещено грамматикой и вызывает InputError.
    """
    if not DEGREE_RE.match(text):
        raise InputError(f"'{text}' - не степень принадлежности "
                         f"(нужно число от 0 до 1)")
    return Fraction(text)


# Авторство: собственная.
def parse_predicate(line):
    """Проверяет имя предиката посылки и возвращает его."""
    name = line.strip()
    if not NAME_RE.match(name):
        raise InputError(f"'{name}' - неверное имя предиката (латинская "
                         f"буква, затем буквы и цифры)")
    return name


# Авторство: собственная.
def parse_names(line, what):
    """Разбирает строку с элементами домена: 'x1 x2 x3' -> ['x1', 'x2', 'x3'].

    what - название домена для сообщения об ошибке. Имена должны
    соответствовать грамматике и не повторяться. Ошибка указывает позицию
    неверного имени.
    """
    found = list(re.finditer(r"\S+", line))      # слова строки с позициями [7]
    if not found:
        raise InputError(f"нет элементов {what}")
    seen = set()
    for m in found:
        name = m.group()
        if not NAME_RE.match(name):
            raise InputError(f"'{name}' - неверное имя элемента {what} "
                             f"(латинская буква, затем буквы и цифры)",
                             m.start())
        if name in seen:
            raise InputError(f"элемент '{name}' повторяется", m.start())
        seen.add(name)
    return [m.group() for m in found]


# Авторство: собственная.
def parse_first_domain(line):
    """Элементы первого домена: имена (см. parse_names) не более MAX_ELEMENTS."""
    names = parse_names(line, "первого домена")
    if len(names) > MAX_ELEMENTS:
        raise InputError(f"элементов первого домена больше {MAX_ELEMENTS}")
    return names


# Авторство: собственная.
def parse_degrees(line, count, what):
    """Разбирает строку из count степеней принадлежности (список Fraction).

    Ошибка указывает позицию неверного числа.
    """
    found = list(re.finditer(r"\S+", line))
    if len(found) != count:
        raise InputError(f"в строке {what} должно быть чисел: {count}, "
                         f"а найдено: {len(found)}")
    result = []
    for m in found:
        try:
            result.append(parse_degree(m.group()))
        except InputError as e:
            e.pos = m.start()
            raise
    return result


# Авторство: собственная.
def split_blocks(text):
    """Делит текст на блоки - группы непустых строк, разделённые пустыми.

    Возвращает список блоков; блок - список строк без пробелов по краям.
    """
    blocks, current = [], []
    for line in text.splitlines():
        line = line.strip()
        if line:
            current.append(line)
        elif current:
            blocks.append(current)
            current = []
    if current:
        blocks.append(current)
    return blocks


# Авторство: собственная.
def read_consequence(block):
    """Блок следствия: строка элементов второго домена и строка степеней.

    Возвращает (ys, b): имена элементов и список степеней.
    """
    if len(block) != 2:
        raise InputError("следствие должно состоять из двух строк: "
                         "элементов второго домена и их степеней")
    ys = parse_names(block[0], "второго домена")
    return ys, parse_degrees(block[1], len(ys), "следствия")


# Авторство: собственная.
def read_rule(block, rows):
    """Блок правила: строка элементов первого домена и rows строк таблицы.

    Строка таблицы соответствует элементу второго домена (в том же
    порядке, что в следствии), столбец - элементу первого домена.
    Возвращает (xs, table), table[j][i] - степень для пары (x_i, y_j).
    """
    xs = parse_first_domain(block[0])
    if len(block) - 1 != rows:
        raise InputError(f"в таблице правила {len(block) - 1} строк, "
                         f"а элементов второго домена {rows}")
    table = [parse_degrees(line, len(xs), "таблицы правила")
             for line in block[1:]]
    return xs, table


# Авторство: формат базы знаний из задания [1]; код собственный.
def parse_kb(text):
    """Разбирает текст базы знаний по грамматике из задания [1].

    Сначала имя предиката посылки и пустая строка, затем два блока
    (следствие и правило) в любом порядке. Возвращает (name, xs, ys, b, R):
    имя предиката, элементы первого и второго доменов, степени следствия и
    таблица правила R[j][i]. Ошибка формата - InputError.
    """
    blocks = split_blocks(text.lstrip("\ufeff"))
    if len(blocks) != 3 or len(blocks[0]) != 1:
        raise InputError("ожидалось: имя предиката, пустая строка, затем "
                         "два блока (следствие и таблица правила), "
                         "разделённые пустой строкой")
    name = parse_predicate(blocks[0][0])
    first, second = blocks[1], blocks[2]
    try:                                   # порядок: следствие, правило
        ys, b = read_consequence(first)
        xs, table = read_rule(second, len(ys))
    except InputError as first_error:
        try:                               # порядок: правило, следствие
            ys, b = read_consequence(second)
            xs, table = read_rule(first, len(ys))
        except InputError:
            raise first_error
    return name, xs, ys, b, table


# Авторство: собственная.
def load_kb(path):
    """Читает файл и разбирает его (см. parse_kb).

    Если файла нет, он слишком большой или не в кодировке UTF-8, вызывает
    InputError с понятным текстом.
    """
    if not os.path.isfile(path):
        raise InputError(f"файл '{path}' не найден")
    if os.path.getsize(path) > MAX_KB_BYTES:
        raise InputError("файл слишком большой")
    try:
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
    except (OSError, UnicodeDecodeError):
        raise InputError("не удалось прочитать файл (нужна кодировка UTF-8)")
    return parse_kb(text)


# ===========================================================================
# 2. Математическая часть
# ===========================================================================
# Авторство: формула из [5]; запись на Python собственная.
def t_norm(a, b):
    """Граничное произведение T(a, b) = max(0, a + b - 1)."""
    return max(ZERO, a + b - ONE)


# Авторство: идея наибольшего решения из [3], [4]; вывод формулы и код
#   собственные.
def upper_bounds(table, b, n):
    """Наибольшее допустимое значение каждого аргумента посылки.

    Условие T(a_i, r_ji) <= b_j равносильно a_i <= 1 + b_j - r_ji, поэтому
    U_i = min(1, min по j от (1 + b_j - r_ji)). Любое решение не больше U.
    """
    return [min([ONE] + [ONE + b[j] - table[j][i] for j in range(len(b))])
            for i in range(n)]


# Авторство: собственная.
def covers(table, b, U):
    """Какие уравнения может "обеспечить" каждый аргумент.

    Уравнение j (при b_j > 0) выполняется, только если хотя бы для одного
    i получается T(a_i, r_ji) = b_j; это возможно лишь при a_i = U_i.
    Возвращает список: для каждого i - множество номеров таких j.
    """
    return [{j for j in range(len(b))
             if b[j] > ZERO and t_norm(U[i], table[j][i]) == b[j]}
            for i in range(len(U))]


# Авторство: собственная.
def minimal_covers(cover, needed):
    """Все минимальные наборы аргументов, покрывающие все нужные уравнения.

    Перебирает подмножества по возрастанию размера и пропускает те, что
    содержат уже найденный набор (они не минимальны). Если needed пусто,
    единственный минимальный набор - пустой.
    """
    found = []
    for size in range(len(cover) + 1):
        for subset in combinations(range(len(cover)), size):
            s = set(subset)
            if any(f <= s for f in found):
                continue
            if needed <= set().union(*[cover[i] for i in s]):
                found.append(s)
    return found


# Авторство: собственная.
def inside(p, q):
    """True, если ящик p целиком лежит в ящике q (проверка по каждой оси)."""
    return all(ql <= pl and ph <= qh for (pl, ph), (ql, qh) in zip(p, q))


# Авторство: собственная.
def minimize(boxes):
    """Убирает из списка ящиков повторы и ящики, лежащие в других ящиках."""
    unique = []
    for box in boxes:
        if box not in unique:
            unique.append(box)
    return [box for box in unique
            if not any(other != box and inside(box, other)
                       for other in unique)]


# Авторство: собственная.
def solve(table, b, n):
    """Находит все наборы (a_1, ..., a_n), для которых для каждого j
    max по i от T(a_i, r_ji) равно b_j.

    Ответ - список "ящиков": ящик - кортеж из n отрезков (lo, hi), набор
    принадлежит ящику, если каждое a_i лежит в своём отрезке. Решение -
    объединение ящиков. Пустой список означает, что решений нет.

    Идея: a_i не больше U_i; для каждого уравнения с b_j > 0 нужен хотя бы
    один аргумент, равный U_i. Выбираем минимальные наборы таких
    аргументов: у выбранных a_i = U_i, у остальных a_i от 0 до U_i.
    """
    U = upper_bounds(table, b, n)
    cover = covers(table, b, U)
    needed = {j for j in range(len(b)) if b[j] > ZERO}
    if not needed <= set().union(*cover):
        return []
    boxes = [tuple((U[i], U[i]) if i in s else (ZERO, U[i])
                   for i in range(n))
             for s in minimal_covers(cover, needed)]
    return minimize(boxes)


# ===========================================================================
# 3. Вывод и диалог
# ===========================================================================
# Авторство: собственная.
def fmt(x):
    """Дробь -> десятичная запись: Fraction(7, 10) -> '0.7' [9]."""
    return format(Decimal(x.numerator) / Decimal(x.denominator), "f")


# Авторство: собственная.
def fmt_range(lo, hi):
    """Одно значение пишется числом, отрезок - в скобках [lo, hi]."""
    return fmt(lo) if lo == hi else f"[{fmt(lo)}, {fmt(hi)}]"


# Авторство: собственная.
def print_solution(name, xs, boxes):
    """Печатает все наборы значений предиката посылки в минимальной записи."""
    args = ", ".join(f"{name}({x})" for x in xs)
    if not boxes:
        print(f"Решений нет: ни один набор ({args}) не подходит.")
        return
    if len(boxes) == 1:
        print(f"Наборы ({args}) - прямое произведение отрезков:")
    else:
        print(f"Наборы ({args}) - объединение {len(boxes)} множеств "
              f"(не прямое произведение):")
    for box in boxes:
        print("  (" + ", ".join(fmt_range(lo, hi) for lo, hi in box) + ")")


# Авторство: собственная.
def print_problem(line, err):
    """Печатает ошибку ввода; если известна позиция - строку со стрелкой ^."""
    print(f"  Ошибка: {err}.")
    if line and err.pos is not None:
        print("    " + line)
        print("    " + " " * err.pos + "^")


# Авторство: собственная.
def print_kb(name, xs, ys, b, table):
    """Печатает условие задачи в формате файла базы знаний.

    Пользователь видит, что именно будет решаться; напечатанное можно
    скопировать в файл и использовать как базу знаний.
    """
    print("\nУсловие задачи (в формате файла базы знаний):")
    print(f"  {name}\n")
    print("  " + " ".join(ys))
    print("  " + " ".join(fmt(v) for v in b) + "\n")
    print("  " + " ".join(xs))
    for row in table:
        print("  " + " ".join(fmt(v) for v in row))


# Авторство: собственная.
def print_help():
    """Справка: что решает программа, формат условия, как читать ответ."""
    print("""
--- Справка ---
Задача: заданы правило - таблица степеней P(x, y) - и следствие - степени
B(y). Нужно найти все наборы значений (P(x1), P(x2), ...) предиката посылки,
для которых при каждом y выполняется
    max(max(0, P(x_i) + R(x_i, y) - 1)) = B(y)   (максимум по i).

Что вводить (все числа - от 0 до 1: 0, 0.5, 1, 1.0; разделитель - пробел,
имена - латинская буква, затем буквы и цифры, имена не повторяются):
  1. имя предиката посылки:             P
  2. элементы второго домена (y):       y1 y2
  3. степени следствия B(y) для них:    0.7 0.5
  4. элементы первого домена (x):       x1 x2 x3
  5. таблицу правила: по одной строке на каждый y (в том же порядке),
     в строке - степень R(x, y) для каждого x:
         для y1:  0.9 0.6 0.8
         для y2:  0.5 0.9 0.7
Каждая строка проверяется сразу; при ошибке она вводится заново.

Как читать ответ: набор (a, [lo, hi], ...) - это значения P(x1), P(x2), ...:
число - значение задано точно, [lo, hi] - любое значение из отрезка.
Если наборов несколько, подходит любой из них (объединение). Запись
минимальна: повторов и вложенных наборов нет.

Файл базы знаний: имя предиката, пустая строка, затем блоки "следствие"
(2 строки: элементы y и степени) и "таблица правила" (строка элементов x
и строки таблицы), разделённые пустой строкой, в любом порядке. Примеры -
в папке knowledge_base.""")


# Авторство: собственная.
def ask(prompt, parser):
    """Просит строку, пока parser её не примет; возвращает результат parser.

    parser получает введённую строку и при ошибке бросает InputError: тогда
    показывается сообщение (со стрелкой под неверным местом), и строка
    запрашивается снова.
    """
    while True:
        line = input(prompt).strip()
        try:
            return parser(line)
        except InputError as e:
            print_problem(line, e)
            print("  Повторите ввод.")


# Авторство: собственная.
def ask_yes_no(prompt):
    """Вопрос «да/нет» с повтором при непонятном ответе (да/нет, д/н, y/n)."""
    while True:
        answer = input(prompt).strip().lower()
        if answer in ("да", "д", "y", "yes"):
            return True
        if answer in ("нет", "н", "n", "no"):
            return False
        print("  Ошибка: ответьте 'да' или 'нет'.")


# Авторство: собственная.
def enter_manually():
    """Ручной ввод условия в консоли (формат - см. print_help).

    Порядок: имя предиката, второй домен и степени следствия, первый домен,
    затем таблица правила по одной строке на каждый элемент второго домена.
    Возвращает (name, xs, ys, b, table).
    """
    print("\n--- Ручной ввод условия (подробнее - пункт 4 меню) ---")
    name = ask("Имя предиката посылки (например, P)> ", parse_predicate)
    ys = ask("Элементы второго домена (например, y1 y2)> ",
             lambda line: parse_names(line, "второго домена"))
    b = ask(f"Степени следствия, {len(ys)} шт. (например, 0.7 0.5)> ",
            lambda line: parse_degrees(line, len(ys), "следствия"))
    xs = ask("Элементы первого домена (например, x1 x2 x3)> ",
             parse_first_domain)
    table = [ask(f"Таблица правила, строка для {y}, чисел: {len(xs)}> ",
                 lambda line: parse_degrees(line, len(xs), "таблицы правила"))
             for y in ys]
    return name, xs, ys, b, table


# Авторство: собственная.
def try_load(path):
    """Загружает базу знаний из файла и сама показывает ошибку.

    При успехе возвращает (name, xs, ys, b, table), при неудаче печатает
    причину и возвращает None.
    """
    try:
        return load_kb(path)
    except InputError as e:
        print(f"  Ошибка: {e}.")
        return None


# Авторство: собственная.
def choose_from_kb_folder():
    """Меню готовых баз знаний из папки knowledge_base.

    Печатает пронумерованный список и просит номер (неверный номер -
    повтор, пустой ввод - назад). Возвращает базу знаний или None.
    """
    files = sorted(f for f in os.listdir(KB_DIR) if f.endswith(".txt")) \
        if os.path.isdir(KB_DIR) else []
    if not files:
        print(f"  В папке '{KB_DIR}' нет файлов баз знаний.")
        return None
    print("\nГотовые базы знаний:")
    for i, file in enumerate(files, start=1):
        print(f"  {i:>2}. {file}")
    while True:
        answer = input("Номер базы знаний (пусто - назад)> ").strip()
        if not answer:
            return None
        if not answer.isdigit() or not 1 <= int(answer) <= len(files):
            print(f"  Ошибка: введите число от 1 до {len(files)}.")
            continue
        loaded = try_load(os.path.join(KB_DIR, files[int(answer) - 1]))
        if loaded is not None:
            return loaded


# Авторство: собственная.
def choose_file_by_path():
    """Загрузка базы знаний по введённому имени файла.

    Путь можно вводить в кавычках. При ошибке показывается причина и путь
    запрашивается снова; пустой ввод - назад. Возвращает базу знаний или
    None.
    """
    while True:
        path = input("Имя файла базы знаний (пусто - назад)> ")
        path = path.strip().strip("\"'")
        if not path:
            return None
        loaded = try_load(path)
        if loaded is not None:
            return loaded


# Авторство: собственная.
def choose_source():
    """Главное меню: как задать условие.

    Пункты: вручную, готовый вариант, файл, справка, выход. Неверный пункт
    - повтор. Возвращает условие для решения или None, если выбран выход.
    """
    while True:
        print("\nКак задать условие?")
        print("  1 - ввести вручную")
        print("  2 - выбрать готовую базу знаний (папка knowledge_base)")
        print("  3 - загрузить из файла (ввести имя файла)")
        print("  4 - справка: что вводить и как читать ответ")
        print("  0 - выход")
        choice = input("Ваш выбор> ").strip()
        if choice == "0":
            return None
        if choice == "4":
            print_help()
            continue
        if choice == "1":
            loaded = enter_manually()
        elif choice == "2":
            loaded = choose_from_kb_folder()
        elif choice == "3":
            loaded = choose_file_by_path()
        else:
            print("  Ошибка: введите 0, 1, 2, 3 или 4.")
            continue
        if loaded is not None:
            return loaded


# Авторство: собственная.
def main():
    """Точка входа: повторяет «выбрать условие - решить - спросить, ещё ли».

    Ctrl+C и обрыв ввода (Ctrl+D или Ctrl+Z) обрабатываются без аварийного
    завершения. Возвращает 0 - код успешного завершения.
    """
    print("Обратный нечёткий логический вывод")
    print("Композиция: max(max(0, x + y - 1)). Справка - пункт 4 меню.")
    try:
        while True:
            source = choose_source()
            if source is None:
                break
            name, xs, ys, b, table = source
            print_kb(*source)
            print()
            print_solution(name, xs, solve(table, b, len(xs)))
            if not ask_yes_no("\nРешить ещё одну задачу? (да/нет): "):
                break
    except (EOFError, KeyboardInterrupt):
        print("\nВвод прерван. Завершение работы.")
    return 0


if __name__ == "__main__":
    sys.exit(main())