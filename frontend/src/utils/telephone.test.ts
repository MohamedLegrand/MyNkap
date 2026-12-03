import { describe, expect, it } from 'vitest';
import { composerTelephone, decouperTelephone, longueurAttendue, paysParCode } from './telephone';

describe('telephone', () => {
  const cm = paysParCode('CM');
  const ci = paysParCode('CI');

  it('compose le numéro international en retirant espaces et 0 local', () => {
    expect(composerTelephone(cm, '655 50 03 93')).toBe('+237655500393');
    expect(composerTelephone(cm, '0655500393')).toBe('+237655500393');
    expect(composerTelephone(ci, '0707070707')).toBe('+2250707070707');
  });

  it('découpe un numéro enregistré en pays + partie nationale', () => {
    expect(decouperTelephone('+2250707070707')).toEqual({ pays: ci, national: '0707070707' });
    expect(decouperTelephone('+237655500393')).toEqual({ pays: cm, national: '655500393' });
    expect(decouperTelephone('')).toEqual({ pays: cm, national: '' });
    expect(decouperTelephone('237641212750').national).toBe('641212750');
  });

  it('signale une longueur incorrecte', () => {
    expect(longueurAttendue(cm, '6555')).toBe('9');
    expect(longueurAttendue(cm, '655500393')).toBeNull();
    expect(paysParCode('XX')).toBe(cm);
  });
});
