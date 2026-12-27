import { download } from './download';

describe('download', () => {
  it('saves under the given name and frees the temporary address', () => {
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);
    const free = vi.spyOn(URL, 'revokeObjectURL').mockImplementation(() => undefined);
    vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:x');
    download(new Blob(['a']), 'lista.xlsx');
    expect((click.mock.contexts[0] as HTMLAnchorElement).download).toBe('lista.xlsx');
    expect(free).toHaveBeenCalledWith('blob:x');
    vi.restoreAllMocks();
  });
});
