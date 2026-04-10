# Spec 034: Mobile Compatibility & Responsive Operations
<!-- Auto-generated from specs/034-mobile-compatibility/spec.md -->
<!-- Generated: 2026-03-26T00:09:19.086272+00:00 -->

## Contents

- [1. Overview](#1-overview)
  - [VVV Doctrine Alignment](#vvv-doctrine-alignment)
- [2. Responsive Design System](#2-responsive-design-system)
  - [2.1 Breakpoint Architecture](#21-breakpoint-architecture)
  - [2.2 Layout Adaptation Rules](#22-layout-adaptation-rules)
  - [2.3 Typography Scale (Mobile)](#23-typography-scale-mobile)
- [3. Touch Interaction System](#3-touch-interaction-system)
  - [3.1 Touch Target Requirements](#31-touch-target-requirements)
  - [3.2 Gesture Support](#32-gesture-support)
  - [3.3 Hover-Free Design](#33-hover-free-design)
- [4. Performance Budgets (Velox — Mobile)](#4-performance-budgets-velox-mobile)
  - [4.1 Loading Performance](#41-loading-performance)
  - [4.2 Runtime Performance](#42-runtime-performance)
  - [4.3 Asset Optimization](#43-asset-optimization)
- [5. Offline & PWA Capabilities](#5-offline-pwa-capabilities)
  - [5.1 Progressive Web App](#51-progressive-web-app)
  - [5.2 Offline Capabilities](#52-offline-capabilities)
- [6. Accessibility (Vigilans — Mobile)](#6-accessibility-vigilans-mobile)
  - [6.1 WCAG 2.1 AA Compliance](#61-wcag-21-aa-compliance)
  - [6.2 Mobile-Specific Accessibility](#62-mobile-specific-accessibility)
- [7. Device Testing Matrix](#7-device-testing-matrix)
  - [7.1 Required Test Devices](#71-required-test-devices)
  - [7.2 Testing Tools](#72-testing-tools)
- [8. Security (Vigilans — Mobile)](#8-security-vigilans-mobile)
  - [8.1 Mobile Security Considerations](#81-mobile-security-considerations)
  - [8.2 Authentication (Mobile)](#82-authentication-mobile)
- [9. Implementation Architecture](#9-implementation-architecture)
  - [9.1 CSS Architecture](#91-css-architecture)
  - [9.2 Component Strategy](#92-component-strategy)
- [10. CI/CD Integration](#10-cicd-integration)
  - [10.1 Mobile CI Jobs](#101-mobile-ci-jobs)
- [11. Success Criteria](#11-success-criteria)

---

## 1. Overview

SLATE must deliver a complete mobile experience across phones, tablets, and hybrid devices.
This is not a "responsive afterthought" — mobile is a first-class operational surface.

### VVV Doctrine Alignment

| Pillar | Mobile Application |
|--------|-------------------|
| **Velox** (Swift) | < 2s load on 4G, < 100ms touch response, lazy-loaded assets |
| **Versutus** (Clever) | Adaptive layouts, context-aware UI, offline-capable |
| **Vigilans** (Vigilant) | Touch-safe security (no accidental destructive actions), accessibility |

---

## 2. Responsive Design System

### 2.1 Breakpoint Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                    SLATE BREAKPOINT SYSTEM                           │
├─────────────────────────────────────────────────────────────────────┤
│                                                                     │
│   XS:  320px – 479px    (Phone portrait)                           │
│   SM:  480px – 767px    (Phone landscape / small tablet)           │
│   MD:  768px – 1023px   (Tablet portrait)                          │
│   LG:  1024px – 1439px  (Tablet landscape / small desktop)        │
│   XL:  1440px+          (Desktop / ultrawide)                      │
│                                                                     │
│   Design tokens:                                                    │
│     --slate-bp-xs: 320px                                           │
│     --slate-bp-sm: 480px                                           │
│     --slate-bp-md: 768px                                           │
│     --slate-bp-lg: 1024px                                          │
│     --slate-bp-xl: 1440px                                          │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

### 2.2 Layout Adaptation Rules

| Component | XS-SM (Phone) | MD (Tablet) | LG-XL (Desktop) |
|-----------|---------------|-------------|------------------|
| Navigation | Bottom tab bar | Side rail (collapsed) | Full sidebar |
| Dashboard panels | Stacked single-column | 2-column grid | 3-4 column grid |
| Agent chat | Full screen overlay | Side panel (40%) | Side panel (30%) |
| Status cards | Horizontal scroll | 2x2 grid | Inline row |
| Task list | Accordion + swipe actions | Table with touch targets | Full data table |
| GPU monitor | Simplified gauge | Dual gauge | Full chart + history |
| Spec viewer | Read-only card view | Split view (list + detail) | Full markdown render |
| Settings | Full screen pages | Tabbed sections | Side-by-side |

### 2.3 Typography Scale (Mobile)

| Element | XS-SM | MD | LG-XL |
|---------|-------|-----|-------|
| H1 | 24px / 1.3 | 28px / 1.3 | 32px / 1.2 |
| H2 | 20px / 1.3 | 22px / 1.3 | 24px / 1.2 |
| Body | 16px / 1.5 | 16px / 1.5 | 14px / 1.5 |
| Caption | 12px / 1.4 | 12px / 1.4 | 12px / 1.4 |
| Code | 14px / 1.4 | 14px / 1.4 | 13px / 1.4 |

---

## 3. Touch Interaction System

### 3.1 Touch Target Requirements

| Element | Minimum Size | Spacing | Justification |
|---------|-------------|---------|---------------|
| Buttons | 48 x 48 px | 8px gap | WCAG 2.5.8 / Material guidelines |
| Interactive icons | 44 x 44 px | 8px gap | Apple HIG |
| List items | Full width x 48px min | 4px divider | Tap accuracy |
| Toggle switches | 52 x 32 px | 16px padding | Thumb reachability |
| Slider handles | 24 x 24 px visual, 48 x 48 px hit area | N/A | Precision control |

### 3.2 Gesture Support

| Gesture | Action | Where Used |
|---------|--------|-----------|
| Tap | Primary action | Everywhere |
| Long press | Context menu / secondary action | Task items, cards |
| Swipe left | Quick action (archive, delete) | Task list, notifications |
| Swipe right | Quick action (complete, approve) | Task list |
| Pull down | Refresh | Dashboard, status views |
| Pinch | Zoom (read-only views) | Spec viewer, logs |
| Two-finger swipe | Navigate between tabs | Main sections |

### 3.3 Hover-Free Design

All hover-dependent interactions MUST have touch alternatives:

| Desktop (Hover) | Mobile (Touch) | Implementation |
|----------------|----------------|----------------|
| Tooltip on hover | Long press → tooltip | `title` attr + touch event |
| Dropdown on hover | Tap to toggle | Click/tap handler |
| Preview on hover | Tap to expand | Inline expansion |
| Contextual actions on hover | Swipe or long press | Gesture recognizer |
| Code highlight on hover | Tap to select | Selection API |

---

## 4. Performance Budgets (Velox — Mobile)

### 4.1 Loading Performance

| Metric | Target (4G) | Target (Wi-Fi) | Tool |
|--------|------------|----------------|------|
| First Contentful Paint | < 1.5s | < 0.8s | Lighthouse |
| Largest Contentful Paint | < 2.5s | < 1.5s | Lighthouse |
| Time to Interactive | < 3.0s | < 1.5s | Lighthouse |
| Cumulative Layout Shift | < 0.1 | < 0.1 | Lighthouse |
| First Input Delay | < 100ms | < 50ms | Lighthouse |
| Total bundle size (gzipped) | < 200KB | < 200KB | Webpack analyzer |

### 4.2 Runtime Performance

| Metric | Target | Enforcement |
|--------|--------|-------------|
| Touch response latency | < 100ms | Performance monitor |
| Scroll frame rate | 60fps sustained | Chrome DevTools |
| Animation frame rate | 60fps | `will-change` + GPU compositing |
| Memory usage | < 150MB | Chrome task manager |
| Battery drain (idle) | < 2% per hour | Device testing |
| Background data | 0 bytes (no background sync) | Network audit |

### 4.3 Asset Optimization

| Strategy | Implementation | Impact |
|----------|---------------|--------|
| Image lazy loading | `loading="lazy"` + Intersection Observer | -40% initial payload |
| Code splitting | Route-based chunks | -60% initial JS |
| Tree shaking | ES modules + dead code elimination | -30% bundle |
| Font subsetting | Latin subset only + `font-display: swap` | -80% font size |
| SVG sprites | Inline SVG sprite sheet | -20 HTTP requests |
| Service worker | Precache critical assets | Instant revisit |
| Compression | Brotli (primary) + gzip (fallback) | -70% transfer |

---

## 5. Offline & PWA Capabilities

### 5.1 Progressive Web App

SLATE dashboard must function as an installable PWA on mobile:

| Feature | Implementation | Status |
|---------|---------------|--------|
| Web App Manifest | `manifest.json` with icons, theme, display | Required |
| Service Worker | Workbox with precache + runtime cache | Required |
| Installable | Meets A2HS criteria | Required |
| Offline dashboard | Cached last-known system state | Required |
| Push notifications | Task completion, alerts, security events | Optional |
| Background sync | Queue commands for when online | Optional |

### 5.2 Offline Capabilities

| Feature | Offline Behavior |
|---------|-----------------|
| System status | Show cached last-known state with "offline" badge |
| Task list | Read-only view of cached tasks |
| Spec viewer | Cached specs readable offline |
| Agent chat | Queued messages sent on reconnect |
| GPU monitor | Show "disconnected" state |
| Settings | Editable, sync on reconnect |

---

## 6. Accessibility (Vigilans — Mobile)

### 6.1 WCAG 2.1 AA Compliance

| Criterion | Requirement | Enforcement |
|-----------|------------|-------------|
| 1.1.1 Non-text Content | Alt text for all images/icons | Axe audit |
| 1.3.1 Info and Relationships | Semantic HTML structure | HTML validator |
| 1.4.3 Contrast (Minimum) | 4.5:1 text, 3:1 UI components | Lighthouse |
| 1.4.4 Resize Text | Up to 200% without loss | Manual test |
| 2.1.1 Keyboard | All functions keyboard-accessible | Tab navigation test |
| 2.4.7 Focus Visible | Clear focus indicators | Visual audit |
| 2.5.5 Target Size | Touch targets ≥ 44 x 44 px | Automated scan |
| 3.1.1 Language of Page | `lang` attribute on `<html>` | HTML validator |
| 4.1.2 Name, Role, Value | ARIA labels on all controls | Axe audit |

### 6.2 Mobile-Specific Accessibility

| Feature | Implementation |
|---------|---------------|
| Screen reader support | VoiceOver (iOS), TalkBack (Android) tested |
| High contrast mode | Respects `prefers-contrast: more` |
| Reduced motion | Respects `prefers-reduced-motion` |
| Dark mode | Respects `prefers-color-scheme: dark` |
| Text scaling | Supports system font scaling up to 200% |
| Haptic feedback | Vibration API for confirmations/errors |

---

## 7. Device Testing Matrix

### 7.1 Required Test Devices

| Platform | Device | Browser | Priority |
|----------|--------|---------|----------|
| iOS 17+ | iPhone 14/15 | Safari | P0 |
| iOS 17+ | iPhone 14/15 | Chrome | P1 |
| iOS 17+ | iPad Air/Pro | Safari | P0 |
| Android 14+ | Pixel 7/8 | Chrome | P0 |
| Android 14+ | Samsung S24 | Samsung Browser | P1 |
| Android 14+ | Samsung Tab S9 | Chrome | P1 |
| Windows 11 | Surface Pro | Edge | P0 |
| Windows 11 | Surface Pro | Chrome | P1 |

### 7.2 Testing Tools

| Tool | Purpose | CI Integration |
|------|---------|---------------|
| Lighthouse CI | Performance, accessibility, PWA | GitHub Actions |
| BrowserStack | Cross-device testing | Manual + scheduled |
| Chrome DevTools Device Mode | Responsive testing | Developer workflow |
| Axe DevTools | Accessibility audit | CI + manual |
| WebPageTest | Performance profiling | Scheduled runs |

---

## 8. Security (Vigilans — Mobile)

### 8.1 Mobile Security Considerations

| Risk | Mitigation | Enforcement |
|------|-----------|-------------|
| Accidental destructive action (fat finger) | Confirmation dialogs for all destructive ops | UI pattern |
| Screen shoulder-surfing | Sensitive data masked by default | Privacy mode |
| Lost device | No persistent auth tokens on mobile | Session management |
| Clipboard exposure | No auto-copy of secrets | PII Scanner integration |
| Screenshot capture | Warn on screenshot of sensitive views | API available (optional) |

### 8.2 Authentication (Mobile)

| Method | Support | Priority |
|--------|---------|----------|
| Biometric (Face ID / Fingerprint) | Preferred | P0 |
| PIN/Pattern | Fallback | P0 |
| OAuth (GitHub) | Web-based flow | P1 |
| Session timeout | 15 min inactive | Required |

---

## 9. Implementation Architecture

### 9.1 CSS Architecture

```css
/* SLATE Mobile-First CSS Architecture */
/* Modified: 2026-02-11T01:25:00Z | Author: COPILOT | Change: Mobile breakpoint system */

:root {
  /* Breakpoints as custom properties */
  --slate-bp-xs: 320px;
  --slate-bp-sm: 480px;
  --slate-bp-md: 768px;
  --slate-bp-lg: 1024px;
  --slate-bp-xl: 1440px;
  
  /* Touch targets */
  --slate-touch-min: 48px;
  --slate-touch-gap: 8px;
  
  /* Mobile typography */
  --slate-font-size-base: 16px;
  --slate-line-height-base: 1.5;
}

/* Mobile-first: base styles are mobile */
/* Then progressively enhance for larger screens */

@media (min-width: 480px)  { /* SM: Phone landscape */ }
@media (min-width: 768px)  { /* MD: Tablet */ }
@media (min-width: 1024px) { /* LG: Desktop */ }
@media (min-width: 1440px) { /* XL: Ultrawide */ }
```

### 9.2 Component Strategy

| Approach | When | Example |
|----------|------|---------|
| Mobile-first CSS | Always | Base styles = mobile, enhance up |
| Conditional rendering | Heavy desktop components | GPU chart → simplified gauge on mobile |
| Lazy components | Non-critical views | Spec viewer, log viewer |
| Platform detection | Native features | Haptic feedback, biometric auth |
| Feature queries | Progressive enhancement | `@supports (display: grid)` |

---

## 10. CI/CD Integration

### 10.1 Mobile CI Jobs

```yaml
mobile-compliance:
  name: "Mobile Compatibility"
  runs-on: [self-hosted, slate]
  steps:
    - name: Lighthouse Mobile Audit
      run: |
        npx lighthouse http://127.0.0.1:8080 \
          --chrome-flags="--headless" \
          --form-factor=mobile \
          --output=json \
          --output-path=lighthouse-mobile.json
        python scripts/check_lighthouse.py lighthouse-mobile.json --min-score 85
    
    - name: Accessibility Audit
      run: npx axe-core http://127.0.0.1:8080 --tags wcag2aa
    
    - name: Touch Target Check
      run: python scripts/check_touch_targets.py --min-size 48
    
    - name: Bundle Size Check
      run: python scripts/check_bundle_size.py --max-gzip 200kb
```

---

## 11. Success Criteria

| Metric | Target | Measurement |
|--------|--------|-------------|
| Lighthouse Mobile Score | > 85 | CI Lighthouse |
| Lighthouse Accessibility | > 90 | CI Lighthouse |
| Touch target compliance | 100% ≥ 48px | Automated scan |
| First Contentful Paint (4G) | < 1.5s | Lighthouse |
| Time to Interactive (4G) | < 3.0s | Lighthouse |
| WCAG 2.1 AA violations | 0 | Axe audit |
| PWA installable | Yes | Lighthouse PWA check |
| Offline dashboard works | Yes | Service worker test |
| Device test matrix pass rate | > 95% | BrowserStack |
| Bundle size (gzipped) | < 200KB | Webpack analyzer |

---
*Source: [specs/034-mobile-compatibility/spec.md](../../../specs/034-mobile-compatibility/spec.md)*
