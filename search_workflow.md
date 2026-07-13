# Google Maps Lead Collection Automation - Workflow Report

## Objective

Build a Python automation that:

1. Reads search queries from `search.xlsx`.

2. Searches each query on Google Maps.

3. Scrolls the results panel until the message:

   "You've reached the end of the list."

   is detected.

4. Extracts the following fields for every business found:

   * Business Name
   * Address
   * Phone Number
   * Website
   * Rating

5. Combines all collected data from all queries.

6. Saves the results into a timestamped Excel file.

7. Creates execution logs and summary statistics.

---

# Input

## Source File

### search.xlsx

Example:

| Query                                |
| ------------------------------------ |
| debt companies in florida            |
| debt settlement companies in florida |
| debt relief companies in florida     |
| credit counseling companies florida  |

The automation reads every row and treats it as a separate Google Maps search.

---

# Processing Workflow

## Step 1: Load Search Queries

The automation opens `search.xlsx`.

Actions:

* Validate file exists.
* Read all rows from the Query column.
* Remove empty rows.
* Remove duplicate queries.
* Create processing queue.

Output:

List of search terms ready for Google Maps search.

---

## Step 2: Open Google Maps

For each query:

1. Launch browser.
2. Open Google Maps.
3. Enter search query.
4. Wait for search results panel to load.

Output:

Google Maps listing panel displayed.

---

## Step 3: Scroll Until End of Results

Purpose:

Ensure every business in the result set is collected.

Process:

1. Focus on the results panel.

2. Continuously scroll downward.

3. Wait for new listings to load.

4. Continue until:

   "You've reached the end of the list."

   becomes visible.

5. Stop scrolling.

Result:

Complete result set loaded.

---

## Step 4: Collect All Listing URLs

After full scrolling:

1. Scan results panel.
2. Extract all business listing links.
3. Remove duplicates.
4. Store unique listing URLs.

Output:

Master list of business records for current search query.

---

## Step 5: Extract Business Information

Visit each business listing individually.

Capture:

### Business Name

Example:

ABC Debt Relief

---

### Address

Example:

123 Main Street
Miami, FL 33101

---

### Phone Number

Example:

(305) 555-1234

---

### Website

Example:

[www.abcdebtrelief.com](http://www.abcdebtrelief.com)

---

### Rating

Example:

4.7

---

### Search Query Source

Store the query that produced the business.

Example:

debt companies in florida

This allows tracking which keyword generated the lead.

---

## Step 6: Data Cleaning

Before saving:

### Normalize

* Trim spaces.
* Remove line breaks.
* Standardize phone numbers.
* Standardize URLs.

### Remove Duplicates

Deduplicate using:

* Business Name + Address

or

* Website

Priority:

Keep only one record per company.

---

# Output Structure

Columns:

| Search Query | Business Name | Address | Phone | Website | Rating |
| ------------ | ------------- | ------- | ----- | ------- | ------ |

Example:

| debt companies in florida | ABC Debt Relief | Miami FL | 3055551234 | abcdebtrelief.com | 4.7 |

---

# Excel Export

## File Naming Convention

Generate filename using current date and time.

Examples:

GoogleMaps_2026-06-25_143000.xlsx

or

FloridaDebtCompanies_2026-06-25_143000.xlsx

Format:

YYYY-MM-DD_HHMMSS

This prevents overwriting previous exports.

---

# Folder Structure

/output

```
GoogleMaps_2026-06-25_143000.xlsx
```

/logs

```
run_2026-06-25_143000.log
```

/input

```
search.xlsx
```

---

# Execution Log

Store:

* Start time
* End time
* Total queries processed
* Total businesses found
* Failed listings
* Duplicate records removed

Example:

Start Time:
2026-06-25 14:30:00

Queries Processed:
4

Businesses Collected:
1,284

Duplicates Removed:
152

Final Records:
1,132

Status:
Completed

---

# Error Handling

If a business page is missing:

* Record blank values.
* Continue processing.

If website unavailable:

* Leave Website empty.

If phone unavailable:

* Leave Phone empty.

If rating unavailable:

* Leave Rating empty.

Automation must never stop because of a single failed listing.

---

# Recommended Final Workflow

search.xlsx

↓

Read Queries

↓

Google Maps Search

↓

Scroll Until
"You've reached the end of the list."

↓

Collect All Listings

↓

Extract:

* Business Name
* Address
* Phone
* Website
* Rating

↓

Remove Duplicates

↓

Create Timestamped Excel File

↓

Save Results

↓

Generate Run Log

↓

Finish
