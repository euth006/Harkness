using System.Windows;
using System.Windows.Controls;
using System.Windows.Media;
using System.Windows.Media.Effects;
using System.Windows.Media.Imaging;

namespace ResetExplode;

/// <summary>
/// O mesmo arco de luz do Qt (interface/ui/vidro.py), desenhado uma vez por tamanho de janela em 1/4 da escala.
/// Nada é desfocado em tempo real: cada cartão recorta da cópia fosca o pedaço que está atrás dele.
/// </summary>
internal static class Luz
{
    internal const double Reducao = 4;
    internal static BitmapSource? Nitida, Fosca;
    internal static Point Origem;
    internal static Size Janela;
    internal static bool Ligada = true;

    static readonly (double, double)[] Anel = { (.60, 0), (.65, .10), (.71, .42), (.77, .95), (.80, .80), (.87, .30), (.94, .08), (1, 0) };
    static readonly (double, double)[] Fio = { (.71, 0), (.75, .35), (.78, .95), (.81, .35), (.86, 0) };

    static RadialGradientBrush Circulo(Point centro, double raio, Color cor, (double Onde, double Alfa)[] paradas)
    {
        var b = new RadialGradientBrush { MappingMode = BrushMappingMode.Absolute, Center = centro, GradientOrigin = centro, RadiusX = raio, RadiusY = raio };
        foreach (var (onde, alfa) in paradas)
            b.GradientStops.Add(new GradientStop(Color.FromArgb((byte)Math.Round(255 * alfa), cor.R, cor.G, cor.B), onde));
        return b;
    }

    static BitmapSource Foto(Visual v, int w, int h)
    {
        var b = new RenderTargetBitmap(w, h, 96, 96, PixelFormats.Pbgra32);
        b.Render(v);
        b.Freeze();
        return b;
    }

    internal static void Desenhar(Size janela, Color fundo)
    {
        Janela = janela;
        int w = Math.Max(2, (int)(janela.Width / Reducao)), h = Math.Max(2, (int)(janela.Height / Reducao));
        var centro = new Point(w * .60, h * 1.14);
        double raio = Math.Max(900 / Reducao, w * 1.26) / 2, topo = centro.Y - raio;
        // A folga em volta evita que o desfoque escureça as bordas.
        var tudo = new Rect(-60, -60, w + 120, h + 120);
        var cena = new DrawingVisual();
        using (var dc = cena.RenderOpen())
        {
            dc.DrawRectangle(new SolidColorBrush(fundo), null, tudo);
            dc.PushOpacity(.92);
            dc.DrawRectangle(Circulo(centro, raio, Color.FromRgb(92, 74, 255), Anel), null, tudo);
            dc.PushOpacityMask(new LinearGradientBrush(Color.FromArgb(0, 0, 0, 0), Colors.Black,
                new Point(0, topo + 2 * raio * .20), new Point(0, topo + 2 * raio * .47)) { MappingMode = BrushMappingMode.Absolute });
            dc.DrawRectangle(Circulo(centro, raio, Color.FromRgb(176, 164, 255), Fio), null, tudo);
        }
        Nitida = Foto(cena, w, h);
        cena.Effect = new BlurEffect { Radius = 24, RenderingBias = RenderingBias.Quality };
        Fosca = Foto(cena, w, h);
    }

    internal static ImageBrush Pincel(BitmapSource img, Rect onde) => new(img)
    {
        ViewboxUnits = BrushMappingMode.Absolute, Stretch = Stretch.Fill, Viewbox = Recorte(onde)
    };

    /// <summary>Retângulo do painel (em DIP) no espaço da imagem reduzida da janela inteira.</summary>
    internal static Rect Recorte(Rect r) => new((r.X + Origem.X) / Reducao, (r.Y + Origem.Y) / Reducao, r.Width / Reducao, r.Height / Reducao);
}

/// <summary>Cartão de vidro fosco: luz desfocada, véu escuro, brilho descendo do topo e contorno fino.</summary>
public sealed class Cartao : Border
{
    static readonly List<Cartao> Vivos = new();
    static readonly Brush Veu = Fixo(new SolidColorBrush(Color.FromArgb(128, 17, 18, 24)));
    static readonly Brush Liso = Fixo(new SolidColorBrush(Color.FromRgb(26, 27, 34)));
    static readonly Brush Brilho = Fixo(new LinearGradientBrush(new GradientStopCollection {
        new(Color.FromArgb(14, 255, 255, 255), 0), new(Color.FromArgb(3, 255, 255, 255), .42) }, 90));
    internal static Visual? Raiz;
    ImageBrush? _luz;

    static Brush Fixo(Brush b) { b.Freeze(); return b; }

    public Cartao()
    {
        Loaded += (_, _) => { if (!Vivos.Contains(this)) Vivos.Add(this); Posicionar(); };
        Unloaded += (_, _) => Vivos.Remove(this);
    }

    /// <summary>Chamado a cada layout (inclui rolagem). Só mexe em quem está visível e mudou de lugar.</summary>
    internal static void Seguir()
    {
        foreach (var c in Vivos) if (c.IsVisible) c.Posicionar();
    }

    internal static void Refazer()
    {
        foreach (var c in Vivos) { c._luz = null; c.InvalidateVisual(); }
    }

    Rect? Onde()
    {
        if (Raiz == null || !IsDescendantOf(Raiz) || RenderSize.Width < 1) return null;
        return Luz.Recorte(TransformToAncestor(Raiz).TransformBounds(new Rect(RenderSize)));
    }

    void Posicionar()
    {
        if (_luz != null && Onde() is Rect r && r != _luz.Viewbox) _luz.Viewbox = r;
    }

    protected override void OnRender(DrawingContext dc)
    {
        var r = new Rect(.5, .5, Math.Max(0, RenderSize.Width - 1), Math.Max(0, RenderSize.Height - 1));
        double c = CornerRadius.TopLeft;
        if (Luz.Ligada && Luz.Fosca != null)
        {
            _luz ??= new ImageBrush(Luz.Fosca) { ViewboxUnits = BrushMappingMode.Absolute, Stretch = Stretch.Fill };
            if (Onde() is Rect onde) _luz.Viewbox = onde;
            dc.DrawRoundedRectangle(_luz, null, r, c, c);
            dc.DrawRoundedRectangle(Veu, null, r, c, c);
        }
        else dc.DrawRoundedRectangle(Liso, null, r, c, c);
        // Um alerta troca o Background do cartão; a cor entra como véu por cima do vidro.
        if (Background != null) dc.DrawRoundedRectangle(Background, null, r, c, c);
        dc.DrawRoundedRectangle(Brilho, null, r, c, c);
        var borda = new LinearGradientBrush(Color.FromArgb(46, 255, 255, 255), Color.FromArgb(22, 255, 255, 255),
            new Point(0, 0), new Point(0, Math.Min(60, r.Height))) { MappingMode = BrushMappingMode.Absolute };
        borda.Freeze();
        dc.DrawRoundedRectangle(null, new Pen(borda, 1), r, c, c);
    }
}
