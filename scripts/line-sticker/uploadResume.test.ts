import { mkdtemp, mkdir, readFile, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import JSZip from 'jszip';
import { expect, it } from 'vitest';
import { syncPackToUploadRoot } from './sync-upload-input.mts';
import { parseEnv, serializeEnv } from './uploadCredentials.mts';

it('re-syncs the selected ZIP and only carries same-set resume state and attachment preference', async () => {
  const dir = await mkdtemp(join(tmpdir(), 'upload-resume-'));
  try {
    const upload = { setName: 'Sample', titleEn: 'Sample', titleZh: '測試', descZh: '', descEn: '' };
    const options = { sourceDir: dir, upload, uploadRoot: join(dir, 'staging') };
    const zip = new JSZip();
    for (const name of ['main', 'tab', '01', '02', '03', '04', '05', '06', '07', '08']) {
      zip.file(name + '.png', 'fixture');
    }
    await writeFile(join(dir, 'Sample.zip'), await zip.generateAsync({ type: 'nodebuffer' }));
    await writeFile(join(dir, 'Sample.md'), 'Sample');
    await mkdir(join(dir, 'sprite_sheets'));
    const { envFilePath } = await syncPackToUploadRoot(options);
    const header = '# LINE Creators Market — Sample';
    const previous = {
      LINE_STICKER_ID: '123', GDRIVE_FOLDER_ID: 'folder', GDRIVE_SHARE_URL: 'fixture',
      ATTACH_REVIEW_FILES: 'false', LINE_CREATOR_ID: '706',
    };
    await writeFile(envFilePath, serializeEnv({
      ...previous, STICKER_COUNT: '40', LINE_UPLOAD_SUBMIT: 'true', LINE_PASSWORD: 'fixture',
    }, header));
    await syncPackToUploadRoot(options);
    const state = parseEnv(await readFile(envFilePath, 'utf8'));
    expect(state).toMatchObject({ ...previous, STICKER_COUNT: '8', LINE_UPLOAD_SUBMIT: 'false' });
    expect(state).not.toHaveProperty('LINE_PASSWORD');
    await expect(syncPackToUploadRoot({ ...options, upload: { ...upload, creatorId: 'other' } }))
      .rejects.toThrow(/different set or creator/);
    await writeFile(envFilePath, serializeEnv(previous, '# LINE Creators Market — Other'));
    await expect(syncPackToUploadRoot(options)).rejects.toThrow(/different set or creator/);
  } finally {
    await rm(dir, { recursive: true, force: true });
  }
});
