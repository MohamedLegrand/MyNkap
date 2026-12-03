import { describe, expect, it } from 'vitest';
import { cheminWebPourLien } from './liensNotifications';

describe('cheminWebPourLien', () => {
  it("traduit un chemin mobile en onglet du tableau de bord", () => {
    expect(cheminWebPourLien('/jarvis')).toBe('/dashboard?tab=jarvis');
    expect(cheminWebPourLien('/epargne/simulateur')).toBe('/dashboard?tab=savings');
    expect(cheminWebPourLien('/recurrences')).toBe('/dashboard?tab=automatisations');
  });

  it('laisse passer les vraies routes web', () => {
    expect(cheminWebPourLien('/retour?token=abc')).toBe('/retour?token=abc');
    expect(cheminWebPourLien('/admin?tab=clients')).toBe('/admin?tab=clients');
  });
});
