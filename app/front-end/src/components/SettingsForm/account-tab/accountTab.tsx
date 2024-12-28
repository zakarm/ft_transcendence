import dynamic from 'next/dynamic';
import { ChangeEvent, useContext } from 'react';
import { toast } from 'react-toastify';
import Crest from '@/components/Crest/Crest';
import styles from '@/components/SettingsForm/Settings.module.css';
import { t } from '@/lib/text';
import { FormContext, SettingsProps } from '../form-components/formContext';
import { GetInput } from '../form-components/input';

// The list of every city weighs more than all the rest of the page, so it comes after it
const CountriesAndCities = dynamic(() => import('../countries-cities/countriesAndCities'), {
  ssr: false,
  loading: () => (
    <>
      {(['country', 'city'] as const).map((name) => (
        <div className="field" key={name}>
          <span>{t(`field.${name}`)}</span>
          <select className="text-input" aria-label={t(`field.${name}`)} disabled />
        </div>
      ))}
    </>
  ),
});

const imageTypes = ['image/gif', 'image/jpeg', 'image/png', 'image/webp'];

function AccountTab() {
  const { updateField, currentAccoutValues, oldAccountValues } = useContext<SettingsProps>(FormContext);

  const readPicture = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!file) return;
    if (!imageTypes.includes(file.type)) {
      toast.warn(t('field.image'));
      return;
    }
    const reader = new FileReader();
    reader.onloadend = () => {
      if (typeof reader.result === 'string') updateField('image_url', reader.result);
    };
    reader.readAsDataURL(file);
  };

  const input = (inputId: string, labelText: string, inputLength = 30) => (
    <GetInput
      inputId={inputId}
      labelText={labelText}
      inputLength={inputLength}
      placeholder={oldAccountValues[inputId]}
    />
  );

  return (
    <>
      <div className={styles.picture}>
        <Crest src={currentAccoutValues['image_url'] as string} gold={false} className={styles.crest} />
        <div>
          <p id="picture-note">{t('settings.pictureNote')}</p>
          <input
            type="file"
            className="visually-hidden"
            accept={imageTypes.join(',')}
            id="file_input"
            aria-describedby="picture-note"
            onChange={readPicture}
          />
          <label htmlFor="file_input" className="button quiet small">
            {t('settings.changePicture')}
          </label>
        </div>
      </div>
      <div className={styles.fields}>
        {input('username', t('field.username'))}
        {input('display_name', t('field.display_name'))}
        {input('first_name', t('field.first_name'))}
        {input('last_name', t('field.last_name'))}
        <CountriesAndCities />
        <div className={styles.row}>{input('email', t('field.email_name'), 55)}</div>
        {input('quote', t('settings.quote'), 25)}
        {input('intro', t('settings.intro'), 45)}
      </div>
    </>
  );
}

export default AccountTab;
