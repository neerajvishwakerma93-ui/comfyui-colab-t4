# ComfyUI on Google Colab (T4 GPU)

यह रिपॉजिटरी **Google Colab (T4 GPU)** पर आधिकारिक [ComfyUI (`Comfy-Org/ComfyUI`)](https://github.com/Comfy-Org/ComfyUI) को एक क्लिक में चलाने के लिए तैयार की गई है।

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/neerajvishwakerma93-ui/comfyui-colab-t4/blob/main/ComfyUI_T4_Colab.ipynb)

## कैसे चालू करें (How to Start)

1. ऊपर **Open in Colab** बटन पर क्लिक करें।
2. दाईं ओर **Connect** बटन पर क्लिक करें।  
   *(इस नोटबुक में पहले से **`T4 GPU`** सेट है। फिर भी अगर CPU दिखे तो **Runtime → Change runtime type → T4 GPU → Save** चुनें।)*
3. ऊपर मेन्यू से **Runtime → Run all** दबाएं (या हर सेल को ऊपर से नीचे तक एक-एक करके चलाएं)।
4. आखिरी स्टेप में एक **`https://....trycloudflare.com`** लिंक दिखेगा—उस पर क्लिक करते ही आपका **ComfyUI** ब्राउज़र में खुल जाएगा!

## काम खत्म होने पर कैसे बंद करें (Important)

Colab के फ्री T4 GPU की लिमिट बचाने के लिए काम खत्म होते ही:
- **Runtime → Disconnect and delete runtime** पर क्लिक कर दें।

## इसमें क्या-क्या शामिल है

- **T4 GPU चेक** (`nvidia-smi` + VRAM/RAM रिपोर्ट)
- **आधिकारिक ComfyUI (`Comfy-Org/ComfyUI`)** और **ComfyUI-Manager** का ऑटो सेटअप
- **Google Drive** से जोड़ने का ऑप्शन (मॉडल/आउटपुट बचाने के लिए, डिफ़ॉल्ट रूप से बंद)
- **हल्का स्टार्टर मॉडल** (SD 1.5 FP16, ~2 GB) + अपना कोई भी कस्टम `.safetensors` मॉडल डाउनलोड करने का बॉक्स
- **Cloudflare Tunnel (`cloudflared`)** से सुरक्षित पब्लिक लिंक
- **हेल्पर सेल (`edge-tts` + `ffmpeg`)**: स्क्रिप्ट से सीन इमेजेज़ + वॉइसओवर जोड़कर MP4 सैंपल वीडियो बनाने के लिए

## 10 मिनट के वीडियो के लिए व्यावहारिक सलाह

फ्री **T4 GPU (15 GB VRAM)** पर हर सेकंड को सीधे AI वीडियो मॉडल (जैसे Wan / LTX) से जनरेट करने में बहुत समय (छोटे 3–5 सेकंड क्लिप के लिए कई मिनट) लगता है।

इसलिए **10 मिनट के वीडियो** के लिए सबसे तेज़ और बढ़िया तरीका है:
1. ComfyUI से स्क्रिप्ट के हर सीन की हाई-क्वालिटी इमेजेज़ बनाना।
2. `edge-tts` से साफ़ हिंदी/अंग्रेज़ी वॉइसओवर बनाना।
3. `ffmpeg` से हल्का ज़ूम/पैन (Ken Burns), ट्रांज़िशन और सबटाइटल्स जोड़कर पूरा MP4 वीडियो तैयार करना।

## तैयार वीडियो कहाँ सेव व डाउनलोड होंगे

- **सीधे डाउनलोड (Colab से):** सेल 5 में `AUTO_DOWNLOAD = True` पहले से चालू है — वीडियो बनते ही सीधे आपके **Downloads** फोल्डर में सेव हो जाता है।
- **GitHub Releases लिंक:** तैयार वीडियो और पैकेज के डायरेक्ट डाउनलोड लिंक [Releases पेज](https://github.com/neerajvishwakerma93-ui/comfyui-colab-t4/releases) पर रखे जाते हैं (बिना Google Drive जोड़े)।
- **वैकल्पिक Google Drive:** अगर आप खुद ड्राइव में रखना चाहें, तो सेल 2 में `USE_GOOGLE_DRIVE = True` चालू कर सकते हैं।
