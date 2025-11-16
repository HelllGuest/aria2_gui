# Proposed Fixes

This document outlines the proposed fixes for the issues identified in the `audit_report.md`.

## 1. Automatic Resume on Startup

*   **Issue**: The `README.md` claims that the application automatically resumes interrupted downloads, but this feature is not implemented.
*   **Proposed Fix**: I will update the `README.md` to remove the claim that the application automatically resumes downloads. The new text will clarify that downloads can be *manually* resumed.

## 2. Anonymous FTP Only

*   **Issue**: The `README.md` states that only anonymous FTP is supported, which is a limitation of the GUI, not the underlying `aria2c` tool.
*   **Proposed Fix**: I will update the `README.md` to clarify that the GUI does not currently support authenticated FTP, but that `aria2c` itself does. This will provide more accurate information to users who may want to use authenticated FTP with `aria2c` directly.

## 3. Cross-Platform UI Bug

*   **Issue**: The application fails to launch on non-Windows systems due to the use of the Windows-specific color `"SystemButtonFace"`.
*   **Proposed Fix**: This issue has already been addressed by replacing all instances of `"SystemButtonFace"` with `"#F0F0F0"` and `"SystemButtonText"` with `"black"`.

## 4. Improved Error Handling

*   **Issue**: The application does not provide clear feedback to the user when a download fails.
*   **Proposed Fix**: I will modify the `download_manager.py` to retrieve the `errorMessage` from the `aria2c` RPC interface when a download fails. This error message will be displayed to the user in a dialog box, providing them with more information about why the download failed.
