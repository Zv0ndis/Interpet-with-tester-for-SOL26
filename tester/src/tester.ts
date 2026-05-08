#!/usr/bin/env node
/**
 * An integration testing script for the SOL26 interpreter.
 *
 * IPP: You can implement the entire tool in this file if you wish, but it is recommended to split
 *      the code into multiple files and modules as you see fit.
 *
 *      Below, you have some code to get you started with the CLI argument parsing and logging setup,
 *      but you are **free to modify it** in whatever way you like.
 *
 * Author: Ondřej Ondryáš <iondryas@fit.vut.cz>
 *
 * AI usage notice: The author used OpenAI Codex to create the implementation of this
 *                  module based on its Python counterpart.
 *
 */

import {
  existsSync,
  lstatSync,
  writeFileSync,
  readdirSync,
  readFileSync,
  unlinkSync,
} from "node:fs";
import { dirname, resolve, join, basename } from "node:path";
import { tmpdir } from "node:os";
import { randomBytes } from "node:crypto";
import { parseArgs } from "node:util";
import { spawnSync } from "node:child_process";

import {
  TestReport,
  TestCaseDefinition,
  TestCaseType,
  UnexecutedReason,
  UnexecutedReasonCode,
  TestCaseReport,
  CategoryReport,
  TestResult,
} from "./models.js";

import { pino } from "pino";

const logger = pino({
  transport: {
    target: "pino-pretty",
    options: {
      colorize: true,
      destination: 2,
    },
  },
});

interface CliArguments {
  tests_dir: string;
  recursive: boolean;
  output: string | null;
  dry_run: boolean;
  include: string[] | null;
  include_category: string[] | null;
  include_test: string[] | null;
  exclude: string[] | null;
  exclude_category: string[] | null;
  exclude_test: string[] | null;
  verbose: number;
  regex_filters: boolean;
}

function writeResult(resultReport: TestReport, outputFile: string | null): void {
  /**
   * Writes the final report to the specified output file or standard output if no file is provided.
   */
  const resultJson = JSON.stringify(resultReport, null, 2);
  if (outputFile !== null) {
    writeFileSync(outputFile, resultJson, "utf8");
    return;
  }

  console.log(resultJson);
}

import { fileURLToPath } from "node:url";

const DOUBLE_LETTER_SHORT_OPTION_NORMALIZATION = new Map<string, string>([
  ["-ic", "--include-category"],
  ["-it", "--include-test"],
  ["-ec", "--exclude-category"],
  ["-et", "--exclude-test"],
]);

const HELP_TEXT = [
  "Usage:",
  "  tester [options] tests_dir",
  "",
  "Positional arguments:",
  "  tests_dir                 Path to a directory with the test cases in the SOLtest format.",
  "",
  "Options:",
  "  -h, --help                Show this help message and exit.",
  "  -r, --recursive           Recursively search for test cases in subdirectories of the provided directory.",
  "  -o, --output <path>       The output file to write the test results to. If not provided, results will be printed to standard output.",
  "  --dry-run                 Perform a dry run: discover the test cases but don't actually execute them.",
  "  -i, --include <value>     Include only test cases with the specified name or category. Can be used multiple times to specify multiple criteria.Can be combined with -ic and -it.",
  "  -ic, --include-category <value>",
  "                            Include only test cases with the specified category. Can be used multiple times to specify multiple accepted categories. Can be combined with -it and -i.",
  "  -it, --include-test <value>",
  "                            Include only test cases with the specified name. Can be used multiple times to specify multiple accepted names. Can be combined with -ic and -i.",
  "  -e, --exclude <value>     Exclude test cases with the specified name or category. Can be used multiple times to specify multiple criteria.Can be combined with -ic and -it.",
  "  -ec, --exclude-category <value>",
  "                            Exclude test cases with the specified category. Can be used multiple times to specify multiple accepted categories. Can be combined with -it and -i.",
  "  -et, --exclude-test <value>",
  "                            Exclude test cases with the specified name. Can be used multiple times to specify multiple accepted names. Can be combined with -ic and -i.",
  "  -g                        When used, the filters specified with -i[ct]/-e[ct] will be interpreted as regular expressions instead of literal strings.",
  "  -v, --verbose             Enable verbose logging output (using once = INFO level, using twice = DEBUG level).",
];

const PARSE_OPTIONS = {
  help: { type: "boolean", short: "h", default: false },
  recursive: { type: "boolean", short: "r", default: false },
  output: { type: "string", short: "o" },
  "dry-run": { type: "boolean", default: false },
  include: { type: "string", short: "i", multiple: true },
  "include-category": { type: "string", multiple: true },
  "include-test": { type: "string", multiple: true },
  exclude: { type: "string", short: "e", multiple: true },
  "exclude-category": { type: "string", multiple: true },
  "exclude-test": { type: "string", multiple: true },
  "regex-filters": { type: "boolean", short: "g", default: false },
  verbose: { type: "boolean", short: "v", multiple: true },
} as const;

function normalizeArgv(argv: string[]): string[] {
  return argv.map((arg) => DOUBLE_LETTER_SHORT_OPTION_NORMALIZATION.get(arg) ?? arg);
}

function printHelp(): void {
  console.log(HELP_TEXT.join("\n"));
}

function listOrNull(values: string[] | undefined): string[] | null {
  if (values === undefined || values.length === 0) {
    return null;
  }

  return values;
}

// Parsing arguments
function parseCliArgumentsRaw(argv: string[]) {
  return parseArgs({
    args: normalizeArgv(argv),
    options: PARSE_OPTIONS,
    allowPositionals: true,
    strict: true,
  } as const);
}

function parseArguments(): CliArguments {
  /**
   * Parses the command-line arguments and performs basic validation a sanitization.
   */
  let parsed: ReturnType<typeof parseCliArgumentsRaw>;

  try {
    parsed = parseCliArgumentsRaw(process.argv.slice(2));
  } catch (error: unknown) {
    const message = error instanceof Error ? error.message : String(error);
    console.error(message);
    process.exit(2);
  }

  const parsedValues = parsed.values;

  if (parsedValues["help"]) {
    printHelp();
    process.exit(0);
  }

  if (parsed.positionals.length !== 1 || parsed.positionals[0] === undefined) {
    console.error("Exactly one positional argument (tests_dir) is required.");
    process.exit(2);
  }

  const args: CliArguments = {
    tests_dir: resolve(parsed.positionals[0]),
    recursive: parsedValues["recursive"],
    output: parsedValues["output"] ?? null,
    dry_run: parsedValues["dry-run"],
    include: listOrNull(parsedValues["include"]),
    include_category: listOrNull(parsedValues["include-category"]),
    include_test: listOrNull(parsedValues["include-test"]),
    exclude: listOrNull(parsedValues["exclude"]),
    exclude_category: listOrNull(parsedValues["exclude-category"]),
    exclude_test: listOrNull(parsedValues["exclude-test"]),
    verbose: parsedValues["verbose"]?.length ?? 0,
    regex_filters: parsedValues["regex-filters"],
  };

  // Check source directory
  if (!existsSync(args.tests_dir) || !lstatSync(args.tests_dir).isDirectory()) {
    console.error("The provided path is not a directory.");
    process.exit(1);
  }

  // Warn if the output file already exists
  if (args.output !== null) {
    const outputParent = dirname(args.output);
    if (!existsSync(outputParent)) {
      console.error("The parent directory of the output file does not exist.");
      process.exit(1);
    }

    if (existsSync(args.output)) {
      logger.warn("The output file will be overwritten: %s", args.output);
    }
  }

  return args;
}

/**
 * Recursively traverses a directory to find relevant test files.
 * @param dir - The directory to traverse.
 * @param recursive - Whether to traverse subdirectories.
 */
function traverseDirectory(dir: string, recursive: boolean): string[] {
  const files: string[] = [];
  const entries = readdirSync(dir, { withFileTypes: true });

  for (const entry of entries) {
    const fullPath = join(dir, entry.name);
    if (entry.isDirectory() && recursive) {
      files.push(...traverseDirectory(fullPath, recursive));
    } else if (entry.isFile() && entry.name.endsWith(".test")) {
      files.push(fullPath);
    }
  }

  return files.sort();
}
/**
 * Parses the content of the given .test file and recognizes all required headers.
 *
 * Test specification:
 * - `*** [desc]` defines the test description (we pick one if missing)
 * - `+++ [category]` defines the category (default BASIC)
 * - `>>> [points]` defines the test weight (default 1 point)
 * - `!C! [codes]` allowed return codes from sol2xml
 * - `!I! [codes]` allowed return codes from solint
 *
 * The module removes the headers after extracting metadata, leaving only the source code itself.
 * (honestly regex would probably be easier but whatever)
 */
interface ParsedTestHeaders {
  category: string;
  description: string | null;
  points: number;
  expectedParserExitCodes: number[] | null;
  expectedInterpreterExitCodes: number[] | null;
  parsedLines: string[];
}

function parseTestHeaders(origLines: string[]): ParsedTestHeaders {
  let category = "BASIC";
  let description: string | null = null;
  let points = 1;
  let expectedParserExitCodes: number[] | null = null;
  let expectedInterpreterExitCodes: number[] | null = null;

  const parsedLines = [...origLines];

  for (let i = 0; i < parsedLines.length; i++) {
    const line = parsedLines[i];
    if (line === undefined) continue;
    if (line.startsWith("+++ ")) {
      category = line.slice(4).trim();
      parsedLines[i] = "";
    } else if (line.startsWith("*** ")) {
      description = line.slice(4).trim();
      parsedLines[i] = "";
    } else if (line.startsWith(">>> ")) {
      const p = parseInt(line.slice(4).trim(), 10);
      if (!isNaN(p)) points = p;
      parsedLines[i] = "";
    } else if (line.startsWith("!C! ")) {
      const codes = line
        .slice(4)
        .trim()
        .split(/\s+/)
        .map((x) => parseInt(x, 10))
        .filter((x) => !isNaN(x));
      if (codes.length > 0) {
        if (expectedParserExitCodes === null) expectedParserExitCodes = [];
        expectedParserExitCodes.push(...codes);
      }
      parsedLines[i] = "";
    } else if (line.startsWith("!I! ")) {
      const codes = line
        .slice(4)
        .trim()
        .split(/\s+/)
        .map((x) => parseInt(x, 10))
        .filter((x) => !isNaN(x));
      if (codes.length > 0) {
        if (expectedInterpreterExitCodes === null) expectedInterpreterExitCodes = [];
        expectedInterpreterExitCodes.push(...codes);
      }
      parsedLines[i] = "";
    }
  }

  return {
    category,
    description,
    points,
    expectedParserExitCodes,
    expectedInterpreterExitCodes,
    parsedLines,
  };
}

function detectTestCaseType(
  isXml: boolean,
  expectedParserExitCodes: number[] | null,
  expectedInterpreterExitCodes: number[] | null
): {
  type: TestCaseType;
  expectedParserExitCodes: number[] | null;
  expectedInterpreterExitCodes: number[] | null;
} {
  if (isXml) {
    if (expectedInterpreterExitCodes === null) {
      if (expectedParserExitCodes !== null) {
        expectedInterpreterExitCodes = expectedParserExitCodes;
      } else {
        expectedInterpreterExitCodes = [0];
      }
    }
    expectedParserExitCodes = null;
    return {
      type: TestCaseType.EXECUTE_ONLY,
      expectedParserExitCodes,
      expectedInterpreterExitCodes,
    };
  }

  if (expectedParserExitCodes === null && expectedInterpreterExitCodes === null) {
    return {
      type: TestCaseType.COMBINED,
      expectedParserExitCodes: [0],
      expectedInterpreterExitCodes: [0],
    };
  } else if (expectedParserExitCodes !== null && expectedInterpreterExitCodes === null) {
    return {
      type: TestCaseType.PARSE_ONLY,
      expectedParserExitCodes,
      expectedInterpreterExitCodes,
    };
  } else if (expectedParserExitCodes === null && expectedInterpreterExitCodes !== null) {
    return {
      type: TestCaseType.COMBINED,
      expectedParserExitCodes: [0],
      expectedInterpreterExitCodes,
    };
  }

  return { type: TestCaseType.COMBINED, expectedParserExitCodes, expectedInterpreterExitCodes };
}

interface ParsedTestData {
  category: string;
  description: string | null;
  points: number;
  expectedParserExitCodes: number[] | null;
  expectedInterpreterExitCodes: number[] | null;
  testSource: string;
  type: TestCaseType;
}

function parseTestFile(testPath: string): ParsedTestData {
  const rawContent = readFileSync(testPath, "utf-8");
  const origLines = rawContent.split(/\r?\n/);

  const headers = parseTestHeaders(origLines);
  const testSource = headers.parsedLines.join("\n").trimStart();

  const isXml = testSource.startsWith("<");
  const typeDetection = detectTestCaseType(
    isXml,
    headers.expectedParserExitCodes,
    headers.expectedInterpreterExitCodes
  );

  return {
    category: headers.category,
    description: headers.description,
    points: headers.points,
    expectedParserExitCodes: typeDetection.expectedParserExitCodes,
    expectedInterpreterExitCodes: typeDetection.expectedInterpreterExitCodes,
    testSource,
    type: typeDetection.type,
  };
}

function matchesFilter(val: string, filters: string[], isRegex: boolean): boolean {
  if (isRegex) {
    return filters.some((f) => new RegExp(f, "i").test(val));
  }
  const valLower = val.toLowerCase();
  return filters.some((f) => f.toLowerCase() === valLower);
}

function checkInclusions(args: CliArguments, name: string, category: string): boolean {
  const inc = args.include ?? [];
  const incCat = args.include_category ?? [];
  const incTest = args.include_test ?? [];

  const hasInclude = inc.length > 0 || incCat.length > 0 || incTest.length > 0;
  if (!hasInclude) return true;

  if (
    inc.length > 0 &&
    (matchesFilter(name, inc, args.regex_filters) ||
      matchesFilter(category, inc, args.regex_filters))
  ) {
    return true;
  }
  if (incCat.length > 0 && matchesFilter(category, incCat, args.regex_filters)) {
    return true;
  }
  if (incTest.length > 0 && matchesFilter(name, incTest, args.regex_filters)) {
    return true;
  }
  return false;
}

function checkExclusions(args: CliArguments, name: string, category: string): boolean {
  const exc = args.exclude ?? [];
  const excCat = args.exclude_category ?? [];
  const excTest = args.exclude_test ?? [];

  if (
    exc.length > 0 &&
    (matchesFilter(name, exc, args.regex_filters) ||
      matchesFilter(category, exc, args.regex_filters))
  ) {
    return true;
  }
  if (excCat.length > 0 && matchesFilter(category, excCat, args.regex_filters)) {
    return true;
  }
  if (excTest.length > 0 && matchesFilter(name, excTest, args.regex_filters)) {
    return true;
  }
  return false;
}

/**
 * Determines if a test matches the specified inclusion/exclusion filters.
 * @param args - The parsed CLI arguments containing filter rules.
 * @param name - The name of the test.
 * @param category - The category of the test.
 */
function isSelected(args: CliArguments, name: string, category: string): boolean {
  if (!checkInclusions(args, name, category)) return false;
  if (checkExclusions(args, name, category)) return false;
  return true;
}

function getExecutablePaths(__dirname: string) {
  const pickExistingPath = (candidates: string[], fallback: string): string => {
    for (const candidate of candidates) {
      if (existsSync(candidate)) return candidate;
    }
    return fallback;
  };

  const sol2xmlCandidates = [
    "/app/sol2xml/sol_to_xml.py",
    resolve(join(__dirname, "..", "sol2xml", "sol_to_xml.py")),
    resolve(join(__dirname, "..", "..", "sol2xml", "sol_to_xml.py")),
  ];
  const defaultSol2xml = pickExistingPath(sol2xmlCandidates, "/app/sol2xml/sol_to_xml.py");

  const solintCandidates = [
    "/app/int/src/solint.py",
    resolve(join(__dirname, "..", "..", "int", "src", "solint.py")),
    resolve(join(__dirname, "..", "int", "src", "solint.py")),
  ];
  const defaultSolint = pickExistingPath(solintCandidates, "/app/int/src/solint.py");

  const sol2xmlPath = process.env["SOL2XML_PATH"] ?? defaultSol2xml;
  const solintPath = process.env["SOLINT_PATH"] ?? defaultSolint;

  const venvPythonFromEnv = process.env["VIRTUAL_ENV"]
    ? join(process.env["VIRTUAL_ENV"], "bin", "python")
    : null;
  const pythonCandidates = [
    process.env["PYTHON_EXECUTABLE"] ?? null,
    venvPythonFromEnv,
    resolve(join(__dirname, "..", "..", ".venv", "bin", "python")),
  ].filter((path): path is string => path !== null);
  const pythonExecutable = pickExistingPath(pythonCandidates, "python3");

  return { sol2xmlPath, solintPath, pythonExecutable };
}

/**
 * Processes the parser phase of the test file execution.
 */
function processParserExecution(
  parsed: ParsedTestData,
  pythonExecutable: string,
  sol2xmlPath: string,
  testName: string,
  unexecuted: Record<string, UnexecutedReason>
) {
  let executeInterpreter = false;
  let testResult = TestResult.PASSED;

  const pAns = spawnSync(pythonExecutable, [sol2xmlPath], {
    input: parsed.testSource,
    encoding: "utf8",
  });

  if (pAns.error) {
    unexecuted[testName] = new UnexecutedReason(
      UnexecutedReasonCode.CANNOT_EXECUTE,
      "Failed running sol2xml"
    );
    return {
      testResult,
      pStdout: null,
      pStderr: null,
      pStatus: null,
      intSourceStr: "",
      executeInterpreter,
      failedToExecute: true,
    };
  }

  const pStdout = pAns.stdout;
  const pStderr = pAns.stderr;
  const pStatus = pAns.status ?? 0;
  const intSourceStr = pAns.stdout;

  if (!parsed.expectedParserExitCodes?.includes(pStatus)) {
    testResult = TestResult.UNEXPECTED_PARSER_EXIT_CODE;
  } else if (pStatus === 0) {
    if (parsed.type === TestCaseType.COMBINED) {
      executeInterpreter = true;
    }
  }

  return {
    testResult,
    pStdout,
    pStderr,
    pStatus,
    intSourceStr,
    executeInterpreter,
    failedToExecute: false,
  };
}

/**
 * Processes the interpreter phase of the test execution, handling semantic and runtime checks.
 */
function processInterpreterExecution(
  parsed: ParsedTestData,
  pythonExecutable: string,
  solintPath: string,
  testName: string,
  unexecuted: Record<string, UnexecutedReason>,
  hasStdin: boolean,
  hasStdout: boolean,
  stdinPath: string,
  stdoutPath: string,
  intSourceStr: string
) {
  let testResult = TestResult.PASSED;
  let intStdout: string | null = null;
  let intStderr: string | null = null;
  let intStatus: number | null = null;
  let diffOutput: string | null = null;

  if (parsed.type === TestCaseType.EXECUTE_ONLY) {
    intSourceStr = parsed.testSource;
  }

  const tmpSourceFile = join(tmpdir(), `sol26_test_${randomBytes(4).toString("hex")}.xml`);
  writeFileSync(tmpSourceFile, intSourceStr, "utf8");

  const runArgs = [solintPath, `--source=${tmpSourceFile}`];
  if (hasStdin) runArgs.push(`--input=${stdinPath}`);

  const iAns = spawnSync(pythonExecutable, runArgs, {
    encoding: "utf8",
    env: { ...process.env, PYTHONPATH: dirname(dirname(dirname(solintPath))) },
  });

  try {
    if (existsSync(tmpSourceFile)) unlinkSync(tmpSourceFile);
  } catch {
    // Ignored
  }

  if (iAns.error) {
    unexecuted[testName] = new UnexecutedReason(
      UnexecutedReasonCode.CANNOT_EXECUTE,
      "Failed running solint"
    );
    return { testResult, intStdout, intStderr, intStatus, diffOutput, failedToExecute: true };
  }

  intStdout = iAns.stdout;
  intStderr = iAns.stderr;
  intStatus = iAns.status ?? 0;

  if (!parsed.expectedInterpreterExitCodes?.includes(intStatus)) {
    testResult = TestResult.UNEXPECTED_INTERPRETER_EXIT_CODE;
  } else if (intStatus === 0 && hasStdout) {
    const expectedOut = readFileSync(stdoutPath, "utf8").trim();
    const actualOut = intStdout.trim();
    if (expectedOut !== actualOut) {
      testResult = TestResult.INTERPRETER_RESULT_DIFFERS;
      diffOutput = `Expected:\n${expectedOut}\n\nActual:\n${actualOut}`;
    }
  }

  return { testResult, intStdout, intStderr, intStatus, diffOutput, failedToExecute: false };
}

/**
 * Executes the complete test pipeline including parser and interpreter stages.
 */
function executeTestPipeline(
  parsed: ParsedTestData,
  pythonExecutable: string,
  sol2xmlPath: string,
  solintPath: string,
  testName: string,
  unexecuted: Record<string, UnexecutedReason>,
  hasStdin: boolean,
  hasStdout: boolean,
  stdinPath: string,
  stdoutPath: string
) {
  let pStdout: string | null = null;
  let pStderr: string | null = null;
  let pStatus: number | null = null;
  let intStdout: string | null = null;
  let intStderr: string | null = null;
  let intStatus: number | null = null;
  let testResult = TestResult.PASSED;
  let diffOutput: string | null = null;
  let executeInterpreter = false;
  let intSourceStr = "";

  if (parsed.type === TestCaseType.PARSE_ONLY || parsed.type === TestCaseType.COMBINED) {
    const res = processParserExecution(
      parsed,
      pythonExecutable,
      sol2xmlPath,
      testName,
      unexecuted
    );
    if (res.failedToExecute) return null;
    pStdout = res.pStdout;
    pStderr = res.pStderr;
    pStatus = res.pStatus;
    intSourceStr = res.intSourceStr;
    executeInterpreter = res.executeInterpreter;
    testResult = res.testResult;
  }

  if (
    testResult === TestResult.PASSED &&
    (parsed.type === TestCaseType.EXECUTE_ONLY || executeInterpreter)
  ) {
    const res = processInterpreterExecution(
      parsed,
      pythonExecutable,
      solintPath,
      testName,
      unexecuted,
      hasStdin,
      hasStdout,
      stdinPath,
      stdoutPath,
      intSourceStr
    );
    if (res.failedToExecute) return null;
    intStdout = res.intStdout;
    intStderr = res.intStderr;
    intStatus = res.intStatus;
    diffOutput = res.diffOutput;
    testResult = res.testResult;
  }

  return { testResult, pStatus, intStatus, pStdout, pStderr, intStdout, intStderr, diffOutput };
}

function processTestFile(
  testPath: string,
  args: CliArguments,
  discovered: TestCaseDefinition[],
  unexecuted: Record<string, UnexecutedReason>,
  results: Record<string, CategoryReport>,
  pythonExecutable: string,
  sol2xmlPath: string,
  solintPath: string
) {
  const parentDir = dirname(testPath);
  const baseNameWithExt = basename(testPath);
  const testName = baseNameWithExt.replace(/\.test$/, "");

  const stdinPath = join(parentDir, `${testName}.in`);
  const stdoutPath = join(parentDir, `${testName}.out`);
  const hasStdin = existsSync(stdinPath);
  const hasStdout = existsSync(stdoutPath);

  let parsed: ParsedTestData;
  try {
    parsed = parseTestFile(testPath);
  } catch (err) {
    unexecuted[testName] = new UnexecutedReason(
      UnexecutedReasonCode.MALFORMED_TEST_CASE_FILE,
      String(err)
    );
    return;
  }

  let def: TestCaseDefinition;
  try {
    def = new TestCaseDefinition({
      name: testName,
      test_source_path: testPath,
      stdin_file: hasStdin ? stdinPath : null,
      expected_stdout_file: hasStdout ? stdoutPath : null,
      test_type: parsed.type,
      description: parsed.description,
      category: parsed.category,
      points: parsed.points,
      expected_parser_exit_codes: parsed.expectedParserExitCodes,
      expected_interpreter_exit_codes: parsed.expectedInterpreterExitCodes,
    });
  } catch (err) {
    unexecuted[testName] = new UnexecutedReason(
      UnexecutedReasonCode.MALFORMED_TEST_CASE_FILE,
      String(err)
    );
    return;
  }

  discovered.push(def);

  if (!isSelected(args, testName, parsed.category)) {
    unexecuted[testName] = new UnexecutedReason(UnexecutedReasonCode.FILTERED_OUT);
    return;
  }

  if (args.dry_run) return;

  if (!results[parsed.category]) {
    results[parsed.category] = new CategoryReport(0, 0, {});
  }

  const pipelineResult = executeTestPipeline(
    parsed,
    pythonExecutable,
    sol2xmlPath,
    solintPath,
    testName,
    unexecuted,
    hasStdin,
    hasStdout,
    stdinPath,
    stdoutPath
  );

  if (!pipelineResult) return;

  const repCat = results[parsed.category];
  if (repCat !== undefined) {
    const isPassed = pipelineResult.testResult === TestResult.PASSED;
    results[parsed.category] = new CategoryReport(
      repCat.total_points + parsed.points,
      repCat.passed_points + (isPassed ? parsed.points : 0),
      {
        ...repCat.test_results,
        [testName]: new TestCaseReport(
          pipelineResult.testResult,
          pipelineResult.pStatus,
          pipelineResult.intStatus,
          pipelineResult.pStdout,
          pipelineResult.pStderr,
          pipelineResult.intStdout,
          pipelineResult.intStderr,
          pipelineResult.diffOutput
        ),
      }
    );
  }
}

function main(): void {
  /**
   * The main entry point for the SOL26 integration testing script.
   * It parses command-line arguments and executes the testing process.
   */

  // Set up logging
  logger.level = "warn";

  // Parse the CLI arguments
  const args = parseArguments();

  if (args.verbose >= 2) {
    logger.level = "debug";
  } else if (args.verbose === 1) {
    logger.level = "info";
  }

  const testFiles = traverseDirectory(args.tests_dir, args.recursive);
  const discovered: TestCaseDefinition[] = [];
  const unexecuted: Record<string, UnexecutedReason> = {};
  const results: Record<string, CategoryReport> = {};

  const __dirname = dirname(fileURLToPath(import.meta.url));
  const { sol2xmlPath, solintPath, pythonExecutable } = getExecutablePaths(__dirname);

  for (const testPath of testFiles) {
    processTestFile(
      testPath,
      args,
      discovered,
      unexecuted,
      results,
      pythonExecutable,
      sol2xmlPath,
      solintPath
    );
  }

  const report = new TestReport({
    discovered_test_cases: discovered,
    unexecuted: unexecuted,
    results: args.dry_run ? null : results,
  });
  writeResult(report, args.output);
}

main();
