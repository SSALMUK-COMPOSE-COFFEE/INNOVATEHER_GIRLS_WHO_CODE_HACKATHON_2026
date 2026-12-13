const IMAGE_TYPES = new Set(["image/png", "image/jpeg", "image/jpg", "image/webp"]);

export const MAX_IMAGE_BYTES = 10 * 1024 * 1024;

export function isAllowedImage(file: File): boolean {
  if (IMAGE_TYPES.has(file.type)) return true;
  return /\.(png|jpe?g|webp)$/i.test(file.name);
}
