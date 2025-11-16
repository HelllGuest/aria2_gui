# Code Audit Report

This report details the discrepancies found between the `README.md` and the actual implementation of the Advanced Aria2 GUI.

## 1. Features Described but Not Implemented

*   **Automatic Resume on Startup**: The `README.md` states, "Resume capability: Automatically resume interrupted downloads." The application does not automatically resume downloads on startup. This feature would require saving the state of active downloads when the application is closed and resuming them when it is relaunched.

## 2. Implemented Features that Behave Differently than Described

*   **Anonymous FTP Only**: The `README.md` claims that the application supports "anonymous FTP only." However, the underlying `aria2c` tool supports authenticated FTP. The GUI does not provide a user interface for entering FTP credentials, but this is a limitation of the GUI, not the underlying tool. The `README.md` should be updated to clarify this.

## 3. Missing or Outdated Setup Instructions

*   The setup instructions are generally accurate, but they do not mention any potential issues with cross-platform compatibility. The use of "SystemButtonFace" and "SystemButtonText" in the UI code is a significant cross-platform issue that prevents the application from launching on non-Windows systems.

## 4. Runtime Errors or Logic Bugs

*   **Cross-Platform UI Bug**: The application fails to launch on non-Windows systems due to the use of the Windows-specific color `"SystemButtonFace"`. This has been addressed by replacing it with a cross-platform-compatible color.

## 5. Untested or Failing Flows

*   The application's error handling for failed downloads could be improved. When a download fails, the status changes to "error," but there is no clear indication to the user about *why* the download failed. The `aria2c` RPC interface provides an `errorMessage` that could be displayed to the user.
