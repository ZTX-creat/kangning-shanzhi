using System;
using System.Text;
using Windows.Media.Ocr;
using Windows.Storage.Streams;
using Windows.Graphics.Imaging;
using Windows.Foundation;

class ReadPhoto {
    static T WaitFor<T>(IAsyncOperation<T> action) {
        while (action.Status == AsyncStatus.Started) System.Threading.Thread.Sleep(15);
        return action.GetResults();
    }
    static void Main() {
        Console.OutputEncoding = new UTF8Encoding(false);
        using (var stream = new InMemoryRandomAccessStream()) {
            using (var writer = new DataWriter(stream)) {
                writer.WriteBytes(Convert.FromBase64String(Console.In.ReadToEnd()));
                WaitFor<uint>(writer.StoreAsync());
                writer.DetachStream();
            }
            stream.Seek(0);
            var decoder = WaitFor(BitmapDecoder.CreateAsync(stream));
            using (var bitmap = WaitFor(decoder.GetSoftwareBitmapAsync())) {
                var engine = OcrEngine.TryCreateFromUserProfileLanguages();
                if (engine == null) Environment.Exit(2);
                var result = WaitFor(engine.RecognizeAsync(bitmap));
                foreach (var line in result.Lines) Console.WriteLine(line.Text);
            }
        }
    }
}
