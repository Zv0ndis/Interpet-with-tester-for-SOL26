# SOL26 Interpret and Tester

This project contains an interpreter for the SOL26 language and an integration testing tool.

## Project Structure

- `int/`: The SOL26 interpreter implemented in Python.
  - `src/solint.py`: Main entry point for the interpreter.
  - `src/interpreter/`: Core logic of the interpreter.
- `tester/`: Integration testing tool implemented in TypeScript/Node.js.
  - `src/tester.ts`: Main entry point for the tester.
  - `sol2xml/`: Utility script to convert SOL26 source code to SOL-XML.
- `Dokumentace.pdf`: Project documentation.

## Requirements

### Interpreter (Python)
- Python 3.10+
- Dependencies: `pydantic`, `pydantic-xml[lxml]`

### Tester (Node.js)
- Node.js 24+
- Dependencies: `pino`, `pino-pretty`
- Development dependencies: `typescript`, `eslint`, `prettier`

## Installation

### Interpreter
1. Navigate to the `int/` directory.
2. Create a virtual environment and install dependencies:
   ```bash
   python -m venv .venv
   source .venv/bin/activate  # On Windows: .venv\Scripts\activate
   pip install -r requirements.txt
   ```

### Tester
1. Navigate to the `tester/` directory.
2. Install dependencies:
   ```bash
   npm install
   ```
3. Build the project:
   ```bash
   npm run build
   ```

## Usage

### Converting SOL26 to SOL-XML
Before interpretation, SOL26 source code must be converted to SOL-XML:
```bash
python tester/sol2xml/sol_to_xml.py input.sol > output.xml
```

### Running the Interpreter
```bash
python int/src/solint.py --source output.xml [--input input_data.txt]
```

### Running the Tester
```bash
cd tester
npm start -- path/to/tests_dir
```

## License
This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
