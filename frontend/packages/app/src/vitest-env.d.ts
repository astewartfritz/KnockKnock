/// <reference types="vitest/globals" />
/// <reference types="@testing-library/jest-dom/vitest" />

// Leaflet ships plain CSS that the bundler handles but TypeScript has no
// declaration for, so importing it is an error without this.
declare module "*.css";
