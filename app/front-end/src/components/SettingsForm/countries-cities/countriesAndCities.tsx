import { useContext, useMemo } from 'react';
import { countryName } from '@/lib/names';
import { t } from '@/lib/text';
import { FormContext, SettingsProps } from '../form-components/formContext';

const cities: { [country: string]: string[] } = require('./countries.min.json');

/** A country, and a city in it. Another country empties the city. */
export default function CountriesAndCities() {
  const { currentAccoutValues, updateField } = useContext<SettingsProps>(FormContext);
  const country = currentAccoutValues['country'] as string;
  const city = currentAccoutValues['city'] as string;

  const countryOptions = useMemo(
    () =>
      Object.keys(cities).map((name) => (
        <option key={name} value={name}>
          {countryName(name)}
        </option>
      )),
    [],
  );
  const cityOptions = useMemo(
    () =>
      Array.from(new Set(cities[country])).map((name) => (
        <option key={name} value={name}>
          {name}
        </option>
      )),
    [country],
  );

  return (
    <>
      <div className="field">
        <label htmlFor="country">{t('field.country')}</label>
        <select
          className="text-input"
          autoComplete="off"
          id="country"
          data-testid="country"
          value={country}
          onChange={(event) => {
            updateField('country', event.target.value);
            updateField('city', '');
          }}
        >
          {/* The place of an older account can be missing from the list */}
          {!(country in cities) && <option value={country}>{country || t('settings.chooseCountry')}</option>}
          {countryOptions}
        </select>
      </div>
      <div className="field">
        <label htmlFor="city">{t('field.city')}</label>
        <select
          className="text-input"
          id="city"
          data-testid="city"
          autoComplete="off"
          value={city}
          onChange={(event) => updateField('city', event.target.value)}
        >
          {!cities[country]?.includes(city) && <option value={city}>{city || '--'}</option>}
          {cityOptions}
        </select>
      </div>
    </>
  );
}
