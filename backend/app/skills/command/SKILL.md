---
name: command
description: Execute system command line commands. Supports shell commands, scripts, and system operations.
---

# Command Execution Skill

Execute system commands via shell.

## Usage

Send the command string as instruction.

## Examples

```
ls -la
npm install
python script.py
```

## Safety

- Dangerous commands (rm, del, format) are logged
- Timeout: 60 seconds
- Use absolute paths when possible
