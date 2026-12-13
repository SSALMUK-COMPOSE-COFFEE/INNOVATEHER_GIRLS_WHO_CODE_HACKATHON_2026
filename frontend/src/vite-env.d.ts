interface ImportMetaEnv {
  readonly VITE_MOCK?: string;
  readonly VITE_API_TARGET?: string;
  readonly VITE_PUBLIC_DEMO?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

declare module "*.css";
