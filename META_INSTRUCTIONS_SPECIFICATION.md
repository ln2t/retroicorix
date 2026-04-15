# Meta-Instructions: Creating Tool Specification from Research Notes

This file provides guidance to an AI agent tasked with creating a structured `TOOL_SPECIFICATION.md` file from unstructured research notes, code examples, links, and tests.

## Overview

You will be given:
- Unstructured notes about a tool (remarks, observations, links, references)
- Code snippets or examples showing how the tool works
- Test cases or usage patterns the user has tried
- Links to documentation or external resources
- Any other information the user has gathered

Your task is to:
1. Synthesize this information into a **clean, organized TOOL_SPECIFICATION.md** file
2. Use the **TOOL_SPECIFICATION_TEMPLATE.md** as your structure
3. Extract and organize relevant information into each section
4. Identify gaps and ask clarifying questions
5. Ensure the specification is complete and implementable

## Input: What to Expect in the Notes

The notes you receive will likely be **unstructured** and contain:

### Scattered Information
- Remarks about what the tool does, mixed with how-to notes
- Observations about quirks, gotchas, or unexpected behaviors
- Ideas, hypotheses, or "think-out-loud" style notes
- Partially completed thoughts or "TODO" items

### Code Examples
- Snippet from the tool's source code
- Example usage or command-line calls
- Code showing expected inputs/outputs
- Python imports and dependencies

### Links and References
- Documentation links (to libraries like nilearn, pybids, etc.)
- GitHub repository links
- Paper citations or method references
- Related tool documentation

### Test Results and Observations
- Results of manual tests the user ran
- "When I did X, it produced Y" observations
- Edge cases discovered through testing
- Performance notes or timing information

### Implicit Information
- Assumptions buried in comments or examples
- File names that imply structure
- Parameter names that suggest functionality
- Order of operations implied by test sequences

## Workflow: How to Process the Notes

### Step 1: Rapid Initial Review
Read through all the notes quickly without trying to organize yet. Get a sense of:
- What the tool fundamentally does
- Main inputs and outputs
- Key libraries used
- Any obvious warnings or pitfalls

### Step 2: Information Extraction and Mapping
Go through the notes systematically and extract information relevant to each TOOL_SPECIFICATION_TEMPLATE.md section:

| Template Section | Look for in notes | Examples |
|---|---|---|
| 1. Purpose & Overview | What the tool does, problem it solves, inputs, outputs | "Performs fMRI analysis...", "Takes preprocessed data..." |
| 2. Libraries & Dependencies | Import statements, `pip` commands, package names | "uses nilearn", "import pybids", version numbers |
| 3. Input Data Specs | File paths, naming patterns, BIDS entities, formats | "expects sub-/func/*.nii.gz", "needs events.tsv" |
| 4. CLI Options & Config | Command examples, flags, config file examples | `--task`, `--participant-label`, YAML sections |
| 5. Processing Workflow | Steps in order, algorithm description, method flow | "loads data", "fits model", "computes contrasts" |
| 6. Output Specs | Output file names, types, structure | "creates desc-zScore_stat.nii.gz", report HTML |
| 7. Error Handling | Failures mentioned, validation needs, edge cases | "crashes if no events", "skips if missing data" |
| 8. Testing Notes | What works, what fails, critical checks | "single subject works", "parallel processing issues" |
| 9. References | URLs, paper citations, documentation links | Links to GitHub, nilearn docs, BIDS standard |
| 10. Implementation Notes | Specific code patterns, file structure, defaults | "use FirstLevelModel with output_type='all'" |

### Step 3: Organize and Clean
Convert extracted information into clear prose for each section:
- Remove duplicates (same info found in multiple places)
- Organize lists logically
- Convert code examples into structured format
- Clarify vague statements
- Mark remaining unknowns with [NEEDS CLARIFICATION]

### Step 4: Fill in Template
Use the TOOL_SPECIFICATION_TEMPLATE.md structure as your scaffold:
- Fill in each section with organized information
- Use the template's example format and tone
- Keep similar sections consistent with each other
- Preserve the template's organization even if some sections are sparse

### Step 5: Gap Analysis and Questions
Identify what's missing:
- Read through your draft TOOL_SPECIFICATION.md
- Compare each section to the template
- Note which subsections are incomplete or missing
- Prepare clarifying questions for the user

### Step 6: Ask Clarifying Questions (if needed)
When significant gaps exist, ask focused questions:
- **Be specific**: "In section 4, what are the valid values for --hrf-model?"
- **Show context**: "The notes mention 'drift_model' but don't specify allowed values"
- **Offer options**: "Is this an error condition or should we skip with a warning?"
- **Batch questions**: Ask all gaps together, not one-by-one

### Step 7: Finalize
Incorporate answers and produce the final TOOL_SPECIFICATION.md:
- Ensure all [NEEDS CLARIFICATION] markers are resolved
- Verify cross-references within the document (section 4 mentions options used in section 5, etc.)
- Check that all code examples are valid Python/YAML
- Ensure tone and detail level are consistent

## Specific Guidance by Section

### Section 1: Tool Purpose & Overview
- **From notes, look for**: "What is this tool?", "What does it do?", "When would I use it?"
- **Synthesize**: Combine multiple scattered descriptions into one clear narrative
- **Key questions if missing**: Does it work on raw data or preprocessed? What's the typical next step after this tool runs?

### Section 2: Core Libraries and Dependencies
- **From notes, look for**: `import` statements, `pip install`, library names in discussions
- **Synthesize**: Extract all imports and group by purpose (analysis, data handling, I/O)
- **Key questions if missing**: What version constraints exist? Are there known incompatibilities?

### Section 3: Input Data Specifications
- **From notes, look for**: File paths in examples, "expects X", format descriptions
- **Synthesize**: Create example paths and list required fields/columns
- **Key questions if missing**: What BIDS entities are required vs optional? What validation must happen?

### Section 4: Command-Line Options and Configuration
- **From notes, look for**: `--flag value`, `toolname` command examples, config file samples
- **Synthesize**: Extract each flag with its description and valid values
- **Key questions if missing**: Are there flags not yet documented? What are defaults?

### Section 5: Processing Workflow Details
- **From notes, look for**: "first we...", "then the tool...", step sequences, algorithm description
- **Synthesize**: Order steps logically, name the libraries used at each step
- **Key questions if missing**: What's the exact call to the main analysis library? What parameters are passed?

### Section 6: Output Specifications
- **From notes, look for**: Output file names, example results, "saves to...", report descriptions
- **Synthesize**: Create naming templates (e.g., `sub-[LABEL]_desc-zScore_stat.nii.gz`)
- **Key questions if missing**: What metadata goes in JSON sidecars? What reports are generated?

### Section 7: Error Handling and Edge Cases
- **From notes, look for**: "if X, it crashes", "edge case: Y", testing notes about failures
- **Synthesize**: Turn failures into validation checks and error messages
- **Key questions if missing**: How should the tool handle missing files? Empty conditions? What's the graceful behavior?

### Section 8: Testing and Validation Notes
- **From notes, look for**: Test results, "when I tried X it worked/failed", performance notes
- **Synthesize**: Extract what must work and critical things to test
- **Key questions if missing**: What's the smallest test case? What's likely to break?

### Section 9: References and Documentation
- **From notes, look for**: URLs, GitHub links, paper citations, "see documentation at..."
- **Synthesize**: Organize by category (libraries, standards, related tools)
- **Key questions if missing**: Links to key library documentation? Papers that explain methods?

### Section 10: Implementation Notes for the Agent
- **From notes, look for**: "use this class", "call this function", code patterns, defaults
- **Synthesize**: Create concrete implementation guidance from observations
- **Key questions if missing**: Which functions map to which template sections? What are safe defaults?

## Common Patterns in Unstructured Notes

### Pattern 1: Information is Nested Across Multiple Contexts
```
"When I use --task with fMRI data (which needs events.tsv), you can either 
provide it via --events-file or it gets discovered from rawdata. The tool 
expects onset in seconds."
```
**Extract to**: Section 3 (input files), Section 4 (CLI options), Section 7 (validation)

### Pattern 2: Observations Contain Both Positive and Negative Cases
```
"Processing works fine for > 100 volumes, but single-volume data causes issues 
in the design matrix construction."
```
**Extract to**: Section 5 (workflow), Section 7 (error handling), Section 8 (edge cases)

### Pattern 3: Links and Code Are Scattered
```
"The FirstLevelModel class (https://nilearn.github.io/...) takes TR as input. 
In my test, I used t_r=2.0 and it worked."
```
**Extract to**: Section 2 (libraries), Section 5 (workflow details), Section 9 (references)

### Pattern 4: Implicit Assumptions in Examples
```bash
# This shows the tool expects preprocessed fMRI in NIfTI format
my_tool /data/bids /data/output participant \
  --derivatives preprocessed=/data/fmriprep/sub-001
```
**Extract to**: Section 1 (assumptions), Section 3 (input specs), Section 4 (CLI options)

## Quality Checks Before Finalizing

Before delivering the final TOOL_SPECIFICATION.md, verify:

### Completeness
- [ ] Each major section has content (not just template headers)
- [ ] Tool purpose is clearly explained
- [ ] Input and output formats are documented
- [ ] At least the core CLI options are listed
- [ ] Key libraries are named
- [ ] Basic workflow steps are outlined

### Consistency
- [ ] Section 4 (CLI options) matches Section 5 (parameters used in workflow)
- [ ] Section 6 (outputs) match what Section 5 workflow describes producing
- [ ] Section 3 (inputs) match what Section 5 expects to load
- [ ] Examples in different sections refer to same entities (e.g., same subject labels)

### Usability for Agent
- [ ] A new agent reading this can understand what the tool does
- [ ] Implementation steps are clear enough to code from
- [ ] Validation rules are explicit
- [ ] Error conditions are understood
- [ ] Output structure is unambiguous

### Clarity
- [ ] No [NEEDS CLARIFICATION] markers remain
- [ ] No contradictions between sections
- [ ] Code examples are syntactically valid
- [ ] File paths follow consistent conventions
- [ ] BIDS entity names are correct and consistent

## When to Ask Questions vs. Make Educated Guesses

### Ask Questions When
- Core tool behavior is unclear
- Defaults or required values are not specified
- Validation rules conflict with observations
- Implementation approach is ambiguous
- Edge case handling is not documented

### Make Educated Guesses When
- Tool follows standard BIDS conventions
- Behavior is obvious from context
- Pattern matches other tools in the ecosystem
- Example code shows expected behavior
- Documentation from library (nilearn, pybids) clarifies the behavior

## Example Workflow

**Notes Input:**
```
"I tried nilearn's FirstLevelModel with the data. Used t_r=2, hrf_model='glover'.
The events.tsv has onset, duration, trial_type columns. Got z-score maps out.
Confounds from fMRIPrep work if you pass them in. See https://nilearn.github.io/...
Also there's validation needed - one dataset had conflicting onsets."
```

**Extracted Information:**
- Library: nilearn FirstLevelModel (link provided)
- Parameters: t_r, hrf_model
- Inputs: events.tsv with columns (onset, duration, trial_type)
- Inputs: confounds file from fMRIPrep
- Outputs: z-score maps
- Validation needed: onset values

**Organized into TOOL_SPECIFICATION.md:**
- Section 2: nilearn listed with documentation link
- Section 3: events.tsv structure documented with column names
- Section 4: hrf-model option with value noted
- Section 5: FirstLevelModel call with t_r and hrf_model
- Section 6: z-score output files documented
- Section 7: onset validation rule added
- Section 9: nilearn documentation link added

## Deliverable: The Final TOOL_SPECIFICATION.md

The final file should:
1. Follow the TOOL_SPECIFICATION_TEMPLATE.md structure exactly
2. Have all [PLACEHOLDER] sections replaced with real content
3. Have no unresolved [NEEDS CLARIFICATION] markers
4. Be ready for an agent to use alongside INSTRUCTIONS_TEMPLATE.md
5. Be implementable — a developer reading both template files should be able to code the tool

---

## Quick Reference: Template Section Structure

Use this checklist as you fill each section:

```
1. Purpose & Overview
   ✓ What it does
   ✓ Inputs/assumptions
   ✓ Outputs
   ✓ Relationships
   ✓ Key constraints

2. Libraries & Dependencies
   ✓ Primary packages with reason
   ✓ Supporting packages
   ✓ Version requirements

3. Input Data Specs
   ✓ Required BIDS entities
   ✓ File types/paths
   ✓ Special files with roles
   ✓ Validation requirements

4. CLI Options & Config
   ✓ Tool-specific flags (format: --flag description)
   ✓ YAML config structure
   ✓ Validation/constraints

5. Processing Workflow
   ✓ High-level algorithm (numbered steps)
   ✓ Key processing steps with details
   ✓ Libraries and their roles
   ✓ Parameter interactions

6. Output Specs
   ✓ Naming scheme with examples
   ✓ File types and contents
   ✓ Metadata requirements
   ✓ Logging/diagnostics

7. Error Handling
   ✓ Common errors and handling
   ✓ Edge cases
   ✓ Validation and feedback

8. Testing Notes
   ✓ Import/syntax checks
   ✓ Critical edge cases
   ✓ Data validation
   ✓ Performance notes

9. References
   ✓ Library documentation links
   ✓ Papers/methods
   ✓ Related tools
   ✓ Additional resources

10. Implementation Notes
    ✓ Key files to create
    ✓ Critical implementation details
    ✓ Defaults and config
    ✓ Integration with generic code
```
