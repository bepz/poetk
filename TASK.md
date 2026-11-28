# TASK.md: poetk MVP

This document defines the scope and requirements of the poetk MVP.
Requirements use **shall** for mandatory behavior and carry IDs so they can
be referenced in issues, commits, and tests.

## 1. Overview

**poetk** (Path of Exile Toolkit) consists of two components:

1. **Framework:** a Python library that lets developers build tools that
   assist players while playing Path of Exile.
2. **Application:** an executable with a graphical user interface that hosts
   and runs these tools.

The long-term goal is to support both Path of Exile 1 and Path of Exile 2.
The MVP supports **Path of Exile 2 only**.

## 2. Scope

### In scope

- Framework for client log parsing, overlay interaction, custom overlay GUI
  elements, and tool configuration.
- Tool discovery via Python entry points.
- In-game overlay with passive and interactive modes.
- Central options dialog with global and tool-specific options.
- System tray icon with an exit action.
- Central configuration management, persistence, and handling of invalid
  configuration.
- One example tool that exercises the framework end to end.
- Windows as the only supported operating system.

### Out of scope

- Support for Path of Exile 1.
- Support for Linux and macOS.
- System tray functionality beyond closing the application.
- Distribution and packaging (installer, frozen executable, PyPI release).
  For the MVP the application is run from source with `uv run poetk`.

## 3. Technology stack

| Technology           | Purpose                                                                                      |
| -------------------- | -------------------------------------------------------------------------------------------- |
| Python 3.14          | Primary language for both the framework and the application.                                 |
| PySide6 (Qt 6)       | GUI: in-game overlay, options dialog, system tray icon, and other graphical components.      |
| Pydantic             | Definition, validation, serialization, and deserialization of configuration models.          |

Pydantic is the foundation for configuration option registration and
persistence. Configuration is stored as TOML (see [CF-7](#6-configuration-management)).
The standard library's `tomllib` only reads TOML, so writing it needs an
additional library (e.g. `tomlkit` or `tomli-w`), which is chosen during
implementation.

## 4. Framework

The framework provides a foundation for tools so that developers don't have
to implement common functionality themselves.

| ID     | Requirement                                                                                                                  |
| ------ | ---------------------------------------------------------------------------------------------------------------------------- |
| FW-1   | The framework shall provide functions and abstractions for reading and parsing the game's client log file.                  |
| FW-2   | The framework shall provide functions and abstractions for interacting with the overlay.                                     |
| FW-3   | The framework shall provide functions and abstractions for creating and managing custom GUI elements within the overlay.     |
| FW-4   | The framework shall let tools define and register tool-specific configuration options as Pydantic models.                    |
| FW-5   | The framework shall let tools access the current values of their registered configuration options.                           |
| FW-6   | Options registered by a tool shall automatically appear in the central options dialog. Tools shall not implement their own options dialog. |
| FW-7   | Tools shall be discovered and loaded via the Python entry point group `poetk.tools`. A tool is an installable Python package that registers itself in this group. |

### 4.1 Client log file

| ID     | Requirement                                                                                                         |
| ------ | ------------------------------------------------------------------------------------------------------------------- |
| LG-1   | On startup, poetk shall try to auto-detect the PoE 2 client log file (`Client.txt`) in the common Steam and standalone install locations. |
| LG-2   | The user shall be able to override the log file path with a global option (see [GO-1](#52-options-dialog)).          |
| LG-3   | If no log file is found and no path is configured, poetk shall start and inform the user. Log-based features stay inactive until a valid path is set. |

## 5. Application GUI

The application provides two primary GUI components: an in-game overlay and a
system tray icon. The options dialog is opened from the overlay.

### 5.1 In-game overlay

| ID     | Requirement                                                                                                         |
| ------ | ------------------------------------------------------------------------------------------------------------------- |
| OV-1   | The application shall render a graphical overlay above the game window.                                             |
| OV-2   | The overlay shall act as a container for GUI elements provided by tools through the framework.                      |
| OV-3   | In **passive mode**, the overlay shall stay visible without intercepting user input intended for the game.          |
| OV-4   | In **interactive mode**, the user shall be able to interact with GUI elements in the overlay.                       |
| OV-5   | The user shall be able to toggle between passive and interactive mode with a system-wide keyboard shortcut that works while the game has focus. The default is `Ctrl+Shift+Space`, and it can be changed in the options dialog (see [GO-2](#52-options-dialog)). |
| OV-6   | The overlay shall show an options icon (cogwheel) that opens the options dialog when clicked in interactive mode.   |
| OV-7   | The overlay's opacity shall be configurable (see [GO-3](#52-options-dialog)).                                        |

### 5.2 Options dialog

| ID     | Requirement                                                                                                         |
| ------ | ------------------------------------------------------------------------------------------------------------------- |
| OD-1   | The application shall provide a central options dialog, accessible through the overlay.                             |
| OD-2   | The options dialog shall contain the **global options** that configure poetk itself.                                |
| OD-3   | The options dialog shall contain the **tool-specific options** registered by tools through the framework.           |
| OD-4   | Tool-specific options shall be grouped by the tool that registered them.                                            |
| OD-5   | The options dialog shall derive its tool-specific fields from the registered configuration models.                  |
| OD-6   | Adding a new tool or configuration option shall not require changes to the core application.                        |

The MVP has these global options:

| ID     | Global option                                                                                                       |
| ------ | ------------------------------------------------------------------------------------------------------------------- |
| GO-1   | **Client log path:** path to `Client.txt`. Empty means auto-detect (see [LG-1](#41-client-log-file)).               |
| GO-2   | **Mode toggle shortcut:** key combination for switching overlay modes. Default `Ctrl+Shift+Space`.                  |
| GO-3   | **Overlay opacity:** transparency of the overlay.                                                                   |
| GO-4   | **Enabled tools:** one switch per installed tool to enable or disable it without uninstalling it.                   |

### 5.3 System tray icon

| ID     | Requirement                                                                                                         |
| ------ | ------------------------------------------------------------------------------------------------------------------- |
| ST-1   | The application shall show an icon in the Windows system tray (notification area).                                 |
| ST-2   | The system tray icon shall provide an action that closes the application.                                           |

## 6. Configuration management

| ID     | Requirement                                                                                                         |
| ------ | ------------------------------------------------------------------------------------------------------------------- |
| CF-1   | The framework shall manage configuration centrally.                                                                 |
| CF-2   | Global and tool-specific options shall be defined as Pydantic models.                                               |
| CF-3   | Configuration models shall support default values, type definitions, and validation constraints.                  |
| CF-4   | Configuration values shall persist across application restarts.                                                     |
| CF-5   | Persisted configuration values shall be loaded and validated on application startup.                               |
| CF-6   | Tools shall not have to implement their own configuration persistence.                                              |
| CF-7   | Configuration shall be stored as a TOML file in the user's config directory (`%APPDATA%\poetk`).                    |

### 6.1 Invalid configuration

Persisted configuration can fail validation, e.g. after a tool changes its
configuration model or after the file was edited by hand.

| ID     | Requirement                                                                                                         |
| ------ | ------------------------------------------------------------------------------------------------------------------- |
| CF-8   | If a tool's persisted configuration is invalid, that tool shall not be started. Other tools and the application shall continue to run. |
| CF-9   | If poetk's global configuration is invalid, the application shall start with the overlay disabled.                  |
| CF-10  | In both cases, the application shall show a dialog that names the affected section and the invalid fields, and lets the user choose how to resolve it:<br>• keep the valid values and reset the invalid ones to defaults,<br>• reset the whole section to defaults, or<br>• leave the section untouched for now (the tool or overlay stays disabled). |
| CF-11  | Before applying a resolution, the application shall create a backup of the configuration file.                      |
| CF-12  | After a resolution is applied, the affected tool or the overlay shall start without restarting the application.     |

## 7. Example tool

The MVP ships one example tool. It proves the framework works end to end and
serves as a reference for tool developers.

| ID     | Requirement                                                                                                         |
| ------ | ------------------------------------------------------------------------------------------------------------------- |
| EX-1   | The example tool shall be a separate package registered via the `poetk.tools` entry point group (see [FW-7](#4-framework)). |
| EX-2   | The example tool shall read the client log through the framework (e.g. to show the current zone).                   |
| EX-3   | The example tool shall display its information in the overlay through the framework's GUI abstractions.            |
| EX-4   | The example tool shall register at least one configuration option that appears in the options dialog.              |
| EX-5   | The example tool shall be documented in the user documentation as a guide for tool developers.                      |
