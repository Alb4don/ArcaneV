### `Overview`

- ArcaneVM is a virtual machine that executes Brainfuck programs encrypted with Fully Homomorphic Encryption.
- Relies on the [nufhe](https://github.com/nucypher/nufhe) library for its FHE implementation.
- ArcaneV is the improved version of [ArcaneVM](https://github.com/Kraks/arcanevm)

<img width="1040" height="630" alt="arcanefront" src="https://github.com/user-attachments/assets/5cefe47d-0abb-4dca-9285-4a269fd0c0e3" />


### `Install`

- Python 3.11 or 3.12 and an OpenCL device are required. nufhe 0.0.3 does not work with NumPy 2.

        python3.12 -m venv .venv
        . .venv/bin/activate
        pip install -r requirements.txt

- The desktop window also needs Tk (`sudo apt install python3-tk` on Debian and Ubuntu).

### `Use`


        from arcanev import run

        run("++[>+++<-]>>", tape_size=5)


- From a terminal, in the directory that contains `arcanev/`:

        python arcanev/run.py arcanev/examples/three_times_three.bf
        python arcanev/run.py program.bf --tape-size 5 --max-cycles 80
        python arcanev/run.py --gui

- The decrypted tape goes to standard output and everything else to standard error. A run always spends the full cycle limit, since stopping early would reveal when the program ended.
- `--backend plaintext` evaluates the same circuit without encryption, which is useful for debugging a program in seconds.

| Exit code | Meaning |
| --- | --- |
| 0 | The program finished |
| 1 | Invalid input or a failed run |
| 2 | Invalid command line |
| 3 | Partial result: cycle limit reached or pointer left the tape |
| 130 | Interrupted |

- In the window, F5 runs, Esc stops after the current cycle, and Ctrl+O opens a file.


### `Architecture`

- The key holder generates keys, encrypts the tape, pointers, opcodes and jump targets, and builds a `VirtualMachine`.
- Each cycle fetches by comparing every encrypted instruction index with the encrypted instruction pointer, then selecting opcode and target.
- It decodes once against the six opcodes. It executes by updating every cell with an encrypted flag that is 1 only for the current cell and matching opcode.
- After the fixed number of cycles the key holder decrypts the tape and both pointers.

- `Number` and `Bit` build arithmetic on `Context`. `NUFHEContext` maps gates to a nufhe virtual machine holding only the cloud key.
- `FakeContext` evaluates the same gates in plaintext.

### `Tests`

      python arcanev/run_tests.py
      ARCANEV_ENCRYPTED_TESTS=1 python -m unittest -v arcanev.testcases.test_encrypted

- The second command needs an OpenCL device.
