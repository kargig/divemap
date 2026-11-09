import { expect, test, describe } from 'vitest';
import { slugify, getDiveSiteSlug, getDivingCenterSlug, generateCleanSlug, getDiveSlug } from '../src/utils/slugify';

describe('slugify utility', () => {
  test('basic slugify works', () => {
    expect(slugify('Hello World!')).toBe('hello-world');
    expect(slugify('  Trim Me  ')).toBe('trim-me');
    expect(slugify('Special@#$Chars')).toBe('special-chars');
    expect(slugify('Café')).toBe('cafe');
    expect(slugify('Curaçao')).toBe('curacao');
    expect(slugify('Hélène Reef')).toBe('helene-reef');
  });

  describe('generateCleanSlug', () => {
    test('removes administrative boilerplate', () => {
      expect(generateCleanSlug(['Greece', 'regional-unit-of-east-attica', 'Katafygi']))
        .toBe('greece-east-attica-katafygi');
    });

    test('deduplicates words', () => {
      expect(generateCleanSlug(['Greece', 'Attica', 'East Attica', 'East Attica Bay']))
        .toBe('greece-attica-east-bay');
    });

    test('handles Naxos boilerplate specifically', () => {
      expect(generateCleanSlug(['Greece', 'Naxos and the lesser cyclades', 'Nima Dive Center']))
        .toBe('greece-naxos-nima-dive-center');
    });

    test('removes municipal-unit boilerplate', () => {
      expect(generateCleanSlug(['Greece', 'Anavissos Municipal Unit', 'Aqualized']))
        .toBe('greece-anavissos-aqualized');
    });
  });

  describe('getDiveSiteSlug', () => {
    test('combines country and name, ignoring missing fields', () => {
      const site = { country: 'Greece', name: 'Blue Hole' };
      expect(getDiveSiteSlug(site)).toBe('greece-blue-hole');
    });

    test('strips verbose region from dive site', () => {
      const site = { country: 'Greece', region: 'regional unit of east attica', name: 'Katafygi' };
      expect(getDiveSiteSlug(site)).toBe('greece-east-attica-katafygi');
    });
  });

  describe('getDivingCenterSlug', () => {
    test('prefers city over region', () => {
      const center = { 
        country: 'Greece', 
        region: 'South Aegean', 
        city: 'Naxos and the lesser cyclades', 
        name: 'Nima Dive Center' 
      };
      expect(getDivingCenterSlug(center)).toBe('greece-naxos-nima-dive-center');
    });

    test('falls back to region if city is missing', () => {
      const center = { 
        country: 'Egypt', 
        region: 'Red Sea', 
        city: null, 
        name: 'Deep Blue' 
      };
      expect(getDivingCenterSlug(center)).toBe('egypt-red-sea-deep-blue');
    });
  });

  describe('getDiveSlug', () => {
    test('uses dive name when available', () => {
      const dive = { id: 266, name: 'Makronissos Canyon 2025-08-31' };
      expect(getDiveSlug(dive)).toBe('makronissos-canyon-2025-08-31');
    });

    test('falls back to dive site name if dive name is missing', () => {
      const dive = { id: 100, dive_site: { name: 'Marianna Wreck' } };
      expect(getDiveSlug(dive)).toBe('marianna-wreck');
    });

    test('falls back to username if dive site and name are missing', () => {
      const dive = { id: 100, user: { username: 'kargig' } };
      expect(getDiveSlug(dive)).toBe('dive-by-kargig');
    });

    test('returns empty string if dive is null', () => {
      expect(getDiveSlug(null)).toBe('');
    });
  });
});
