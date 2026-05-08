"""
This module contains the main logic of the interpreter.

IPP: You must definitely modify this file. Bend it to your will.

Author: Ondřej Ondryáš <iondryas@fit.vut.cz>
"""

import logging
from pathlib import Path
from typing import TextIO

from lxml import etree
from lxml.etree import ParseError
from pydantic import ValidationError

from interpreter.error_codes import ErrorCode
from interpreter.evaluator import Evaluator
from interpreter.exceptions import InterpreterError
from interpreter.input_model import Program
from interpreter.memory import Environment

logger = logging.getLogger(__name__)


class Interpreter:
    """
    The main interpreter class, responsible for loading the source file and executing the program.
    """

    def __init__(self) -> None:
        self.current_program: Program | None = None

    def load_program(self, source_file_path: Path) -> None:
        """
        Reads the source SOL-XML file and stores it as the target program for this interpreter.
        If any program was previously loaded, it is replaced by the new one.

        IPP: If you wish to run static checks on the program before execution, this is a good place
             to call them from.
        """
        logger.info("Opening source file: %s", source_file_path)
        try:
            xml_tree = etree.parse(source_file_path)
        except ParseError as e:
            raise InterpreterError(
                error_code=ErrorCode.INT_XML, message="Error parsing input XML"
            ) from e
        try:
            self._validate_xml_structure(xml_tree)
            self.current_program = Program.from_xml_tree(xml_tree.getroot())  # type: ignore
        except ValidationError as e:
            raise InterpreterError(
                error_code=ErrorCode.INT_STRUCTURE, message="Invalid SOL-XML structure"
            ) from e

    def _validate_xml_structure(self, xml_tree: etree._ElementTree) -> None:
        root = xml_tree.getroot()
        for elem in root.iter():
            self._validate_xml_order(elem)
            self._validate_xml_element(elem)

    def _validate_xml_order(self, elem: etree._Element) -> None:
        if "order" in elem.attrib:
            try:
                val = int(elem.attrib["order"])
                if val <= 0:
                    raise InterpreterError(ErrorCode.INT_STRUCTURE, "Order must be > 0")
            except ValueError:
                raise InterpreterError(ErrorCode.INT_STRUCTURE, "Order must be integer") from None

    def _validate_xml_element(self, elem: etree._Element) -> None:
        if elem.tag == "assign":
            tags = [c.tag for c in elem]
            if tags != ["var", "expr"] and tags != ["var", "expr"]:
                raise InterpreterError(ErrorCode.INT_STRUCTURE, "assign structure invalid")
        elif elem.tag == "block":
            self._validate_xml_block(elem)
        elif elem.tag == "send":
            self._validate_xml_send(elem)

    def _validate_xml_block(self, elem: etree._Element) -> None:
        state = 0
        for c in elem:
            if c.tag == "parameter":
                if state > 0:
                    raise InterpreterError(ErrorCode.INT_STRUCTURE, "parameter after assign")
            elif c.tag == "assign":
                state = 1
            else:
                raise InterpreterError(ErrorCode.INT_STRUCTURE, f"invalid tag in block: {c.tag!r}")

    def _validate_xml_send(self, elem: etree._Element) -> None:
        tags = [c.tag for c in elem]
        if not tags or tags[0] != "expr":
            raise InterpreterError(ErrorCode.INT_STRUCTURE, "send must start with expr")
        for t in tags[1:]:
            if t != "arg":
                raise InterpreterError(
                    ErrorCode.INT_STRUCTURE, f"send child must be arg, got {t!r}"
                )

    def execute(self, input_io: TextIO) -> None:
        """
        Executes the currently loaded program, using the provided input stream as standard input.
        """
        logger.info("Executing program")

        if not self.current_program:
            raise InterpreterError(error_code=ErrorCode.GENERAL_OTHER, message="No program loaded")

        global_env = Environment()

        evaluator = Evaluator(self.current_program, global_env)
        evaluator.input_io = input_io

        evaluator.run()
