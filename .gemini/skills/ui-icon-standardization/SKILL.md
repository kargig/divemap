---
name: ui-icon-standardization
description: Standardize Lucide icons for diving metrics, profile fields, and equipment across the Divemap frontend. Use when adding new features or refactoring UI components to ensure visual consistency.
---

# UI Icon Standardization

## Overview
This skill provides the official mapping of icons to various metrics and data fields in the Divemap application. Maintaining visual consistency is critical for a professional user experience.

## Guidelines

1. **Check First**: Before adding a new icon, check the [Icon Mapping](references/icon_mapping.md) to see if a standard already exists.
2. **Prefer Lucide**: Use Lucide icons whenever possible. If a custom asset is required (e.g., for specific tank configurations), use the assets listed in the mapping.
3. **Accessibility**: Always include a `title` prop on the icon or an `aria-label` if it's used without accompanying text.
4. **Coloring**: Use consistent Tailwind CSS colors:
   - `text-blue-500/600` for primary metrics.
   - `text-gray-400` for secondary or meta information.
   - `text-yellow-500` for warnings or highlighted ratings.

## Usage

When you need to render an icon for a specific field (like Max Depth), refer to the mapping:

- **Max Depth**: Always use `<DepthIcon />` (custom component).
- **Visibility**: Always use `<Eye />`.
- **Dive Count**: Always use `<Notebook />`.

Refer to [references/icon_mapping.md](references/icon_mapping.md) for the full categorized list.

## Resources

### references/
- `icon_mapping.md`: The complete list of standardized icons and their intended contexts.
