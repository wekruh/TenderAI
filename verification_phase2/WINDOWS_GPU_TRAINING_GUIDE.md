# Windows RTX 4060: CUDA QLoRA denemesi

Bu bilgisayara erişim yok; aşağıdaki kod ve sürümler Windows'ta çalıştırılmadı. 4060'ın VRAM miktarını `nvidia-smi` ile ölçün; sürücü, işletim sistemi, CUDA ve bitsandbytes uyumu değişebilir. En az 10 GB boş disk ve GPU kaynakları gözlemleyin. 2/2/1 örnek içeren veri yalnızca smoke test içindir; sonuçları eğitim başarısı saymayın.

PowerShell'de proje klasöründe:

```powershell
cd verification_phase2
py -3.11 -m venv .venv-win
.\.venv-win\Scripts\Activate.ps1
python -m pip install --upgrade pip
nvidia-smi
python -m pip install torch --index-url https://download.pytorch.org/whl/cu128
python -m pip install -r code/windows_requirements.txt
python -c "import torch; print(torch.__version__, torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')"
python code/windows_train.py --data training --output training/windows_adapter --steps 10
```

CUDA wheel/driver uyumu için [PyTorch resmî kurulum seçicisini](https://pytorch.org/get-started/locally/) ve [bitsandbytes kurulum desteğini](https://huggingface.co/docs/bitsandbytes/installation) kontrol edin. Qwen indirimi ağ ve disk gerektirir. OOM'da işlemi durdurup dizi uzunluğu, LoRA hedefleri ve gradient checkpointing'i gözden geçirin; swap veya sürekli tekrarla sistemi zorlamayın. Script loss ve CUDA tahsis tepesini basar, adapter yazar. Güvenilir karşılaştırma için prosedür ayrımlı yeterli insan onaylı veri, gerçek holdout inference ve alan metrikleri ayrıca gerekir. Kod ortamda sözdizimi kontrol edildi, CUDA çalışması doğrulanmadı.
