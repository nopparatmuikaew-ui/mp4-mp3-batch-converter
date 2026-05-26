# MP4 to MP3 Batch Converter (Modern Dark)

GUI สำหรับ import ไฟล์ MP4 หลายไฟล์ แล้วแปลงเป็น MP3 พร้อมตั้งชื่อไฟล์ export ได้ทีละไฟล์

## Features

- Modern dark UI
- Batch convert หลายไฟล์พร้อมกัน
- คุณภาพเสียง 3 ระดับ: 128k / 192k / 320k
- ตั้งชื่อ output MP3 ต่อไฟล์ได้
- กันชื่อซ้ำอัตโนมัติ (`_1`, `_2`, ...)
- Drag-and-drop ไฟล์ `.mp4` ลงหน้าต่างได้เลย
- มี Conversion Log แสดงผลสำเร็จ/ผิดพลาดรายไฟล์
- เลือกลบไฟล์ที่ติ๊กออกจากคิวได้ (`Remove Checked`)
- ล้าง log ได้ทันที (`Clear Log`)
- แปลงแบบขนานหลายไฟล์ พร้อมปรับจำนวน worker

## Setup

1. ติดตั้ง Python 3.10+  
2. ติดตั้ง ffmpeg และเพิ่มใน PATH
3. ติดตั้ง dependency

```powershell
pip install -r requirements.txt
```

> ถ้าไม่ต้องการ drag-and-drop สามารถใช้ปุ่ม Import ได้ตามปกติ

## Run

```powershell
python app.py
```

## Taskbar Icon (Windows)

- วางไอคอนที่ `assets/app_icon.png`
- แอปจะสร้าง `assets/app_icon.ico` อัตโนมัติ (ครั้งแรกที่เปิด)
- หลังจากนั้น Windows จะใช้ `.ico` สำหรับหน้าต่างและ taskbar ได้เสถียรกว่า

## How to use

1. กด `Import MP4 Files` และเลือกหลายไฟล์
2. แก้ชื่อไฟล์ export ในช่องด้านขวาของแต่ละรายการ (ไม่ต้องใส่ `.mp3`)
3. เลือกคุณภาพเสียง
4. กด `Select Export Folder`
5. กด `Convert Batch`
