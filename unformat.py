#!/usr/bin/env python3
"""
MUSHcode Formatter
Converts nicely formatted MUSHcode into uploadable format (one command per line)
"""

import sys
import re
import argparse


def parse_variable_definitions(lines):
    """Extract variable definitions from @@ @VAR=value comments."""
    variables = {}
    pattern = re.compile(r'@@\s*@(\w+)\s*=\s*(.+)')

    for line_num, line in enumerate(lines, 1):
        match = pattern.match(line.strip())
        if match:
            var_name = match.group(1).strip()
            var_value = match.group(2).strip()
            variables[var_name] = var_value

    return variables


def load_external_definitions(filepath):
    """Load variable definitions from external file."""
    try:
        with open(filepath, 'r') as f:
            lines = f.readlines()
        return parse_variable_definitions(lines)
    except FileNotFoundError:
        print(f"Error: Definitions file '{filepath}' not found")
        sys.exit(1)
    except Exception as e:
        print(f"Error reading definitions file '{filepath}': {e}")
        sys.exit(1)


def parse_cli_definitions(args_list):
    """Parse -D VAR=value command line arguments."""
    variables = {}
    pattern = re.compile(r'(\w+)\s*=\s*(.+)')

    for arg in args_list:
        match = pattern.match(arg)
        if not match:
            print(f"Error: Invalid -D format '{arg}'. Expected: -D VAR=value")
            sys.exit(1)
        var_name = match.group(1).strip()
        var_value = match.group(2).strip()
        variables[var_name] = var_value

    return variables


def substitute_variables(text, variables):
    """
    Replace {{VAR_NAME}} patterns with variable values.
    Returns (substituted_text, list_of_undefined_variables)
    """
    pattern = re.compile(r'\{\{(\w+)\}\}')
    undefined_vars = []

    def replacer(match):
        var_name = match.group(1)
        if var_name in variables:
            return variables[var_name]
        else:
            if var_name not in undefined_vars:
                undefined_vars.append(var_name)
            return match.group(0)  # Leave as-is for error reporting

    substituted = pattern.sub(replacer, text)
    return substituted, undefined_vars


def format_mushcode(input_text, variables=None):
    """
    Convert formatted MUSHcode to uploadable format.
    Optionally substitute variables.

    Rules:
    - Lines starting with @@ (comments) are kept as-is
    - Lines starting with & (attributes) have continuations joined
    - Lines starting with @ (commands) are kept as-is
    - Indented lines are continuations, joined to previous line
    - Trailing spaces are preserved when joining continuations
    - Empty lines and markdown fences are removed
    """
    lines = input_text.split('\n')
    output = []
    current_command = None
    
    for line in lines:
        # Skip markdown code fences
        if line.strip().startswith('```'):
            continue
            
        # Skip empty lines
        if not line.strip():
            continue
        
        # Check if this is a continuation line (starts with whitespace)
        is_continuation = line[0].isspace() if line else False
        
        # Comments - keep as-is
        if line.strip().startswith('@@'):
            if current_command:
                output.append(current_command)
                current_command = None
            output.append(line.strip())
            continue
        
        # Command lines starting with & or @
        if line.strip().startswith(('&', '@')) and not is_continuation:
            # Save previous command if exists
            if current_command:
                output.append(current_command)
            current_command = line.lstrip()  # Remove leading indent only, keep trailing spaces
        
        # Continuation lines
        elif is_continuation and current_command:
            # Remove leading indent only, keep trailing spaces
            current_command += line.lstrip()
        
        # If it's not a continuation and we don't have a command started,
        # this might be a standalone line
        elif not current_command:
            if line.strip():
                output.append(line.strip())
    
    # Don't forget the last command
    if current_command:
        output.append(current_command)

    result_text = '\n'.join(output)

    # Perform variable substitution if variables provided
    if variables:
        result_text, undefined_vars = substitute_variables(result_text, variables)

        if undefined_vars:
            print(f"\nError: Undefined variables referenced:")
            for var in undefined_vars:
                print(f"  - {{{{{var}}}}}")
            print(f"\nDefined variables: {', '.join(sorted(variables.keys())) if variables else '(none)'}")
            sys.exit(1)

    return result_text


def unformat_mushcode(input_text, variables=None):
    """
    Convert uploadable MUSHcode back to formatted version.
    Optionally substitute variables.
    (Basic implementation - adds line breaks after each command)
    """
    lines = input_text.split('\n')
    output = []

    for line in lines:
        if line.strip().startswith('@@'):
            output.append(line)
        elif line.strip().startswith('&'):
            # For attributes, try to break on logical sections
            # This is a basic version - could be enhanced
            output.append(line)
        elif line.strip().startswith('@'):
            output.append(line)
        elif line.strip():
            output.append(line)

    result_text = '\n'.join(output)

    # Perform variable substitution if variables provided
    if variables:
        result_text, undefined_vars = substitute_variables(result_text, variables)

        if undefined_vars:
            print(f"\nError: Undefined variables referenced:")
            for var in undefined_vars:
                print(f"  - {{{{{var}}}}}")
            print(f"\nDefined variables: {', '.join(sorted(variables.keys())) if variables else '(none)'}")
            sys.exit(1)

    return result_text


def main():
    # Parse arguments
    parser = argparse.ArgumentParser(
        description='Format or unformat MUSHcode with variable substitution'
    )
    parser.add_argument('input_file', help='Input .mush file')
    parser.add_argument('output_file', nargs='?', help='Output file (stdout if omitted)')
    parser.add_argument('--unformat', action='store_true', help='Unformat mode')
    parser.add_argument('-D', '--define', action='append', dest='cli_defs',
                        metavar='VAR=value', help='Define variable (can be used multiple times)')
    parser.add_argument('-f', '--defs-file', dest='defs_file',
                        help='Load variable definitions from file')

    args = parser.parse_args()

    # Read input file
    try:
        with open(args.input_file, 'r') as f:
            input_text = f.read()
            input_lines = input_text.split('\n')
    except FileNotFoundError:
        print(f"Error: File '{args.input_file}' not found")
        sys.exit(1)

    # Build variables dictionary with correct precedence
    variables = {}

    # 1. In-file definitions (lowest priority)
    in_file_vars = parse_variable_definitions(input_lines)
    variables.update(in_file_vars)

    # 2. External file definitions (medium priority)
    if args.defs_file:
        external_vars = load_external_definitions(args.defs_file)
        variables.update(external_vars)

    # 3. CLI definitions (highest priority)
    if args.cli_defs:
        cli_vars = parse_cli_definitions(args.cli_defs)
        variables.update(cli_vars)

    # Process the file (only pass variables if any were defined)
    variables_to_pass = variables if variables else None
    if args.unformat:
        result = unformat_mushcode(input_text, variables_to_pass)
    else:
        result = format_mushcode(input_text, variables_to_pass)

    # Output
    if args.output_file:
        with open(args.output_file, 'w') as f:
            f.write(result)
        print(f"Output written to {args.output_file}")
    else:
        print(result)


if __name__ == '__main__':
    main()

