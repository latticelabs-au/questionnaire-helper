# Questionnaire helper

A single web page for filling in a questionnaire that was sent as an Excel spreadsheet.

Choose **Start default questionnaire** for the included blank 344-statement workbook, or **Choose a custom spreadsheet** for your own Excel file. Answer one statement at a time, review your answers, and download the workbook with your responses in column C.

## Privacy

- Everything runs in the browser on your own device.
- The spreadsheet and the answers are never uploaded. The page's own security policy (`connect-src 'none'`) stops it from making any network connection.
- Progress is saved in the browser's local storage on that device until you press "Clear everything from this device".
- No accounts, no cookies, no analytics, no external scripts or fonts.
- Nothing is scored.

## What the spreadsheet needs

Item numbers 1, 2, 3 and so on in column A, the statements beside them in column B, and the answers go in column C. Instructions written above the first statement are shown at the top of the page.

## Using it offline

Save `index.html` and open it in a web browser. The default workbook is embedded in the page, so both options work offline.

It needs a current browser: Chrome, Edge, Firefox, or Safari 16.4 or later.

## Licence

The app code is licensed under MIT by Lattice Labs.
