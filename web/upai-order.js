// Commit 6a2a4f9 made late inputs optional, so ComfyUI builds widgets required first.
// The current tables are the required-then-optional order, the legacy tables the saved order.

export const CURRENT_WIDGET_ORDER = {
  "UPAIMask": [
    "index",
    "image_index",
    "required",
    "invert",
    "grow",
    "blur",
    "mask",
    "mode",
    "ref_size",
    "area_strength",
    "area_bounds",
    "upai_areas",
    "tool_brush",
    "tool_segment",
    "tool_ellipse",
    "tool_rect",
    "tool_eraser",
    "tool_invert",
    "tool_refine",
  ],
  "UPAIModel": [
    "id",
    "name",
    "description",
    "kind",
    "enabled",
    "price_per_run_usd",
    "role",
    "prompt_reference_label",
    "prompt_reference_label_image",
    "prompt_reference_label_video",
    "prompt_reference_label_audio",
  ],
  "UPAIOutput": ["format", "crf", "preview", "upai_job", "mask_output", "fps"],
};

export const LEGACY_WIDGET_ORDER = {
  "UPAIMask": {
    "7": ["index", "image_index", "required", "invert", "grow", "blur", "mask"],
    "12": [
      "mode",
      "index",
      "image_index",
      "required",
      "invert",
      "grow",
      "blur",
      "mask",
      "ref_size",
      "area_strength",
      "area_bounds",
      "upai_areas",
    ],
    "19": [
      "mode",
      "index",
      "image_index",
      "required",
      "invert",
      "grow",
      "blur",
      "mask",
      "ref_size",
      "area_strength",
      "area_bounds",
      "upai_areas",
      "tool_brush",
      "tool_segment",
      "tool_ellipse",
      "tool_rect",
      "tool_eraser",
      "tool_invert",
      "tool_refine",
    ],
  },
  "UPAIModel": {
    "10": [
      "id",
      "name",
      "description",
      "kind",
      "enabled",
      "price_per_run_usd",
      "prompt_reference_label",
      "prompt_reference_label_image",
      "prompt_reference_label_video",
      "prompt_reference_label_audio",
    ],
    "11": [
      "id",
      "name",
      "description",
      "kind",
      "role",
      "enabled",
      "price_per_run_usd",
      "prompt_reference_label",
      "prompt_reference_label_image",
      "prompt_reference_label_video",
      "prompt_reference_label_audio",
    ],
  },
  "UPAIOutput": {
    "4": ["format", "crf", "preview", "upai_job"],
    "6": ["mask_output", "format", "crf", "preview", "upai_job", "fps"],
  },
};

const MODEL_ROLES = new Set([
  "generate",
  "upscale",
  "remove_background",
  "segment",
  "clean_up",
  "restore",
  "blur_background",
  "interpolate",
]);

const WIDGET_DEFAULTS = {
  UPAIMask: {
    mode: "single",
    ref_size: 1024,
    area_strength: 1.0,
    area_bounds: "default",
    upai_areas: "",
    tool_brush: true,
    tool_segment: true,
    tool_ellipse: true,
    tool_rect: true,
    tool_eraser: true,
    tool_invert: true,
    tool_refine: true,
  },
  UPAIModel: { role: "generate" },
  UPAIOutput: { mask_output: false, fps: 24.0 },
};

function isKnownRole(value) {
  return typeof value === "string" && MODEL_ROLES.has(value);
}

function remapByOrder(nodeType, values, legacyNames) {
  const currentNames = CURRENT_WIDGET_ORDER[nodeType];
  const defaults = WIDGET_DEFAULTS[nodeType] ?? {};

  return currentNames.map((name) => {
    const legacyIndex = legacyNames.indexOf(name);
    if (legacyIndex >= 0 && legacyIndex < values.length) return values[legacyIndex];
    if (Object.hasOwn(defaults, name)) return defaults[name];
    const currentIndex = currentNames.indexOf(name);
    return values[currentIndex];
  });
}

function remapMask(values) {
  if (values[0] === "single" || values[0] === "areas") {
    const legacy =
      values.length === 12
        ? LEGACY_WIDGET_ORDER.UPAIMask["12"]
        : LEGACY_WIDGET_ORDER.UPAIMask["19"];
    return remapByOrder("UPAIMask", values, legacy);
  }
  if (values.length === 7) {
    return remapByOrder("UPAIMask", values, LEGACY_WIDGET_ORDER.UPAIMask["7"]);
  }
  return values;
}

function remapModel(values) {
  if (values.length === 10) {
    return remapByOrder("UPAIModel", values, LEGACY_WIDGET_ORDER.UPAIModel["10"]);
  }
  const roleIndex = CURRENT_WIDGET_ORDER.UPAIModel.indexOf("role");
  const hasRoleElsewhere = values.some(
    (value, index) => index !== roleIndex && isKnownRole(value),
  );
  if (!isKnownRole(values[roleIndex]) && hasRoleElsewhere) {
    return remapByOrder("UPAIModel", values, LEGACY_WIDGET_ORDER.UPAIModel["11"]);
  }
  return values;
}

function remapOutput(values) {
  if (values.length === 4) {
    return remapByOrder("UPAIOutput", values, LEGACY_WIDGET_ORDER.UPAIOutput["4"]);
  }
  const maskIndex = CURRENT_WIDGET_ORDER.UPAIOutput.indexOf("mask_output");
  const hasBooleanElsewhere = values.some(
    (value, index) => index !== maskIndex && typeof value === "boolean",
  );
  if (typeof values[maskIndex] !== "boolean" && hasBooleanElsewhere) {
    return remapByOrder("UPAIOutput", values, LEGACY_WIDGET_ORDER.UPAIOutput["6"]);
  }
  return values;
}

/**
 * Reorder legacy widgets_values into the current widget order.
 * Returns the same array when the values are already current.
 */
export function remapWidgets(nodeType, values) {
  if (!Array.isArray(values)) return values;
  if (nodeType === "UPAIMask") return remapMask(values);
  if (nodeType === "UPAIModel") return remapModel(values);
  if (nodeType === "UPAIOutput") return remapOutput(values);
  return values;
}
