---
name: food-composition-evidence-review
description: "Compare published food-composition records using consistent serving and preparation units."
version: 1.0.0
author: Agent Scientist
license: MIT
metadata:
  sci:
    category: science/clinical-research
    tags: [science, clinical-research]
  upstream:
    url: https://github.com/mims-harvard/ToolUniverse
    revision: 9b8381515637f7e6724fd698442adf0571b604f9
---

# Food Composition Evidence Review

## Inputs and dependencies

An approved food composition source or supplied published records. Some lookup providers require credentials. Discover and inspect available lookup schemas before querying an enabled connector.

## ToolUniverse lookup

In the reviewed ToolUniverse connection, look for `FoodDataCentral_search_foods`, `FoodDataCentral_get_food` using the enabled tools. Inspect the current operation schema before running it. Use an approved equivalent source if the operation is unavailable and the task permits it. Report a missing operation or credential when the requested lookup cannot run.

## Workflow

1. Confirm the food description, form, preparation, and reference release. Distinguish branded, survey, and analytic records.
2. Compare edible weight, serving basis, and nutrient units. Preserve measured, imputed, and missing figures as separate data states.
3. Document assumptions when converting serving sizes. Keep conclusions at the food composition evidence level.

## Deliverable

A nutrient record comparison with units, original identifiers, and missing values.

## Sources

- [ToolUniverse nutrition-food-composition](https://github.com/mims-harvard/ToolUniverse/blob/9b8381515637f7e6724fd698442adf0571b604f9/skills/tooluniverse-nutrition-food-composition/SKILL.md)
